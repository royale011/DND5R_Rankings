"""New adventure-day benchmark. The original range engine stays replayable.

The default task schedule and approved local shares are reused. Only an
enrolled measurement can reach this edition's cross-domain aggregation.
"""

from dataclasses import dataclass
from fractions import Fraction as F

from strength.adventure import day_ranges as legacy
from strength.adventure import local_mix
from strength.adventure.chain_catalog import require
from strength.score_ranges import Span

Coordinate = legacy.Coordinate
days = legacy.days
repeats = legacy.repeats
support = legacy.support


@dataclass(frozen=True)
class Enrolled:
    measurement: legacy.Measurement
    design: repeats.Design

    def __post_init__(self):
        require(type(self.measurement) is legacy.Measurement, "unmeasured day")
        checked(self.measurement.key, self.design, (), ())

    @property
    def total(self):
        return self.measurement.total


# This is an equal test allocation, not a forecast of enemy tactics.
ROAD_TEST = repeats.Site("3A/exits/XMM-v1", "exact", (F(1, 2), F(1, 2)))


@dataclass(frozen=True)
class RoadEdge(repeats.Edge):
    route: str


def both_roads(origin, *, same, split):
    """Bind two mutually exclusive continuations to the same pre-reveal state."""
    require(repeats.text(origin), "missing pre-reveal state")
    return repeats.Node(
        ROAD_TEST.name,
        (
            RoadEdge(0, origin, same, "default"),
            RoadEdge(1, origin, split, "split"),
        ),
    )


def road_input(samples):
    for start, tree in samples:
        require(
            type(tree) is repeats.Node
            and tree.site == ROAD_TEST.name
            and type(tree.children) is tuple
            and len(tree.children) == 2
            and all(type(t) is RoadEdge for t in tree.children)
            and tuple((t.index, t.route) for t in tree.children)
            == ((0, "default"), (1, "split"))
            and tree.children[0].origin == tree.children[1].origin,
            "3A requires both enemy routes from one pre-reveal state",
        )
        yield start, tree


def road_effect(a, b, *, split_share=F(1, 2)):
    """Weighted result or net gain. A sensitivity read cannot change the design."""
    require(isinstance(a, Span) and isinstance(b, Span), "two route intervals required")
    p = repeats.unit(split_share)
    return a.scale(1 - p) + b.scale(p)


def checked(key, design, own, ref):
    require(
        isinstance(key, Coordinate) and isinstance(design, repeats.Design),
        "missing task",
    )
    if key.day == "3A":
        require(
            key.level == 11 and design.sites[:1] == (ROAD_TEST,),
            "3A test must have equal shares",
        )
        own, ref = road_input(own), road_input(ref)
    else:
        require(
            all(z.name != ROAD_TEST.name for z in design.sites),
            "3A conditions on another task",
        )

    return tuple(own), tuple(ref)


def measure(key, plan, design, own, ref):
    party, control = checked(key, design, own, ref)
    return Enrolled(legacy.measure(key, plan, design, party, control), design)


def collect(menu, rotation, design, profiles, reserve, *, registered):
    require(type(menu) is local_mix.Menu, "unexpected menu")
    candidates = tuple(profiles)
    control = tuple(reserve)
    for v in candidates:
        require(
            type(v) is local_mix.Observations and type(v.party) is tuple,
            "unbound profile",
        )
        checked(menu.key, design, v.party, control)
    return Enrolled(
        local_mix.collect(
            menu, rotation, design, candidates, control, registered=registered
        ),
        design,
    )


def validated(rows):
    for row in rows:
        require(type(row) is Enrolled, "this edition requires an enrolled result")
        yield row.measurement


def combine(identity, cap, protocol, shares, rows):
    return legacy.combine(identity, cap, protocol, shares, validated(rows))


def with_other_domains(identity, cap, protocol, shares, rows, other, curves):
    return legacy.with_other_domains(
        identity, cap, protocol, shares, validated(rows), other, curves
    )


def verify_schedule(cap):
    """One 3A in the schedule. The two roads divide only its internal share."""
    pairs = list(days(cap))
    rows = dict(pairs)
    require(
        len(rows) == len(pairs) and sum(k == "3A" for _, k in rows) == int(cap >= 11),
        "repeated or lost 3A",
    )
    if cap >= 11:
        total = rows[11, "3A"]
        parts = tuple(total * x for x in ROAD_TEST.probabilities)
        require(
            sum(parts) == total and parts == (total / 2, total / 2),
            "mismatched condition weights",
        )
    return pairs
