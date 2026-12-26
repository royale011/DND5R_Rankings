"""Aggregate approved 4-person rotations; diagnostic evidence stays outside this adapter.

Raw day outcomes remain fractions of one day. Only a complete level and
its declared role shares may become a stage contribution in percentage points.
The released, two-party scalar adapter is deliberately unchanged.
"""

from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache

from strength.adventure import current_bank
from strength.adventure import repeated_scoring as repeats
from strength.adventure import rotation_scoring as support
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest
from strength.contracts import ENVIRONMENTS, GROUP_WEIGHTS, LEVELS, tier
from strength.score_ranges import Span, career, describe, eligible_levels, project


@lru_cache(4)
def schedule(stage):
    require(type(stage) is int and 1 <= stage <= 4, "unknown tier")
    return tuple(sorted(current_bank.plan(stage).allocation().items()))


def days(cap):
    """All current tasks in published levels only; retain equal weight per level."""
    for stage, n in eligible_levels(cap).items():
        first, last = LEVELS[stage - 1]
        for (level, day), weight in schedule(stage):
            if level <= cap:
                yield (level, day), weight * F(last - first + 1, n)


@dataclass(frozen=True)
class Coordinate:
    identity: str
    route: str
    environment: str
    level: int
    day: str
    protocol: str

    def __post_init__(self):
        require(
            all(
                repeats.text(k)
                for k in (self.identity, self.route, self.protocol, self.day)
            )
            and self.environment in ENVIRONMENTS
            and type(self.level) is int
            and 1 <= self.level <= 20
            and (self.level, self.day) in dict(schedule(tier(self.level))),
            "unbound coordinate",
        )


@dataclass(frozen=True)
class Measurement:
    key: Coordinate
    batch: tuple[Span, Span]
    pairing: str

    @property
    def total(self):
        return (self.batch[0] + self.batch[1]).scale(F(1, 2))

    def __post_init__(self):
        require(
            isinstance(self.key, Coordinate)
            and type(self.batch) is tuple
            and len(self.batch) == 2
            and all(
                isinstance(v, Span) and -1 <= v.low <= v.high <= 1 for v in self.batch
            )
            and type(self.pairing) is str
            and len(self.pairing) == 64
            and set(self.pairing) <= set("0123456789abcdef"),
            "incomplete measurement",
        )


def reviewed(plan, design, own, ref):
    """The per-leaf eligibility bit comes from source and endpoint acceptance upstream."""
    require(
        isinstance(plan, support.Rotation) and isinstance(design, repeats.Design),
        "unregistered cohort",
    )
    used = set()

    def check(tree):
        if isinstance(tree, repeats.Leaf):
            require(
                tree.rank_eligible and tree.receipt not in used,
                "diagnostic or duplicate endpoint",
            )
            used.add(tree.receipt)
        else:
            require(isinstance(tree, repeats.Node), "unmeasured endpoint")
            for edge in tree.children:
                check(edge.result)

    def read(items):
        for start, tree in items:
            check(tree)
            yield start, tree

    return plan.compare(design, read(own), read(ref))


def measure(key, plan, design, own, ref):
    rows = reviewed(plan, design, own, ref)
    n = len(support.TRIOS)
    mass = F(1, n)
    bounds = tuple(
        Span(sum(z.low for z in part) * mass, sum(z.high for z in part) * mass)
        for part in (rows[:n], rows[n:])
    )
    # Pack one record per independent start. Origin names can differ
    # between teams. Opponent, seating and dice schedule must be paired.
    paired = digest(
        [
            support.VERSION,
            [[[z.seed, z.order, z.trio] for z in wave] for wave in plan.batches],
            [(k.name, k.mode, list(map(str, k.probabilities))) for k in design.sites],
        ]
    )
    return Measurement(key, bounds, paired)


def combine(identity, cap, protocol, shares, measurements):
    # Shares belong to growth choices. Extra tests never create another share.
    require(
        shares
        and all(repeats.text(k) and 0 < repeats.unit(v) <= 1 for k, v in shares.items())
        and sum(shares.values()) == 1,
        "missing growth share",
    )
    slot_weights = dict(days(cap))
    require(
        all(
            sum(v for (l, _), v in slot_weights.items() if tier(l) == t) == 1
            for t in eligible_levels(cap)
        ),
        "missing published day",
    )
    expected = {
        (env, l, k, s)
        for (l, k) in slot_weights
        for env in ENVIRONMENTS
        for s in shares
    }
    links = {}
    out = defaultdict(lambda: Span.point(0))
    for m in measurements:
        require(isinstance(m, Measurement), "missing result")
        c = m.key
        slot = (c.environment, c.level, c.day, c.route)
        require(
            c.identity == identity and c.protocol == protocol and slot in expected,
            "unmatched or extra measurement",
        )
        expected.remove(slot)
        require(
            links.setdefault(slot[:3], m.pairing) == m.pairing,
            "role branches used different starts",
        )
        w = (
            slot_weights[c.level, c.day]
            * shares[c.route]
            * 100
            * F(str(GROUP_WEIGHTS["days"]))
        )
        for named, bounds in zip(("a", "b", "all"), (*m.batch, m.total), strict=True):
            k = named, c.environment, tier(c.level)
            out[k] = out[k] + bounds.scale(w)
    require(not expected, "complete both environments before scoring")
    return dict(out)


def with_other_domains(identity, cap, protocol, shares, rows, other, curves):
    """Join pre-weighted, reviewed non-day contributions from this same edition.

    Other domains are already in pp. Never populate the old fixed-team rows
    with a copy of the rotation, and never add the previous days a second time.
    """
    task = combine(identity, cap, protocol, shares, rows)
    groups = tuple(g for g in GROUP_WEIGHTS if g != "days")
    require(
        set(other)
        == {(identity, protocol, b, env, t, g) for b, env, t in task for g in groups}
        and all(isinstance(q, Span) for q in other.values()),
        "missing or mixed non-day coverage",
    )
    results = {}
    for b in ("all", "a", "b"):
        net = {
            env: {
                t: sum(
                    (other[identity, protocol, b, env, t, g] for g in groups),
                    task[b, env, t],
                )
                for t in eligible_levels(cap)
            }
            for env in ENVIRONMENTS
        }
        if b == "all":
            results[b] = career(cap, net, curves)
        else:
            # Both confirmation batches retain the same possible environments
            # as the combined career. Neither may pick its own best shelf.
            results[b] = {
                t: describe(
                    t, {e: project(net[e][t], curves[t]) for e, _ in reading.choices}
                )
                for t, reading in results["all"].items()
            }
    return results
