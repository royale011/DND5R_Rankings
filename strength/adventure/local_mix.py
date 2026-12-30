"""Inside a fixed career branch, use predeclared weights for the current opening.

Independent representative sheets may change with the adventure or level.
A played handoff follows its actual predecessor. Neither case changes the
career's outer share or the number of paired starts.
"""

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F

from strength.adventure import day_ranges as scores
from strength.adventure import mission_registry
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest

Span = scores.Span


def fingerprint(v):
    return type(v) is str and len(v) == 64 and set(v) <= set("0123456789abcdef")


def published(p):
    """Recover simple rational shares only within the generator's roundoff.
    Never silently drop a row or renormalize incomplete evidence.
    """
    require(type(p) in (F, int, float) and 0 < p <= 1, "invalid declared weight")
    if type(p) is not float:
        return F(p)
    share = F(str(p)).limit_denominator(10**8)
    require(share > 0 and abs(share - F(str(p))) < F(1, 10**12), "unverified rounding")
    return share


def shares(rows):
    merged = Counter()
    for stamp, p in rows:
        require(fingerprint(stamp), "missing card proof")
        merged[stamp] += published(p)
    require(merged and sum(merged.values()) == 1, "missing choice mass")
    return tuple(sorted(merged.items()))


def average(distribution, values):
    ledger = shares(distribution)
    require(
        type(values) is dict
        and set(values) == {stamp for stamp, _ in ledger}
        and all(type(v) is Span for v in values.values()),
        "missing or mismatched profile",
    )
    return sum((values[k].scale(p) for k, p in ledger), Span.point(0))


@dataclass(frozen=True)
class Menu:
    """One career x one environment x one task. origin attests pre-play
    assignment, including permitted sources, roster, and fixed history.
    A prior run cannot be replaced by an independent cross-section.
    """

    key: scores.Coordinate
    origin: str
    choices: tuple[tuple[str, F], ...]
    policy: str | None = None

    def __post_init__(self):
        require(
            type(self.key) is scores.Coordinate
            and fingerprint(self.origin)
            and type(self.choices) is tuple
            and all(
                type(v) is tuple and len(v) == 2 and type(v[1]) is F
                for v in self.choices
            )
            and self.choices == shares(self.choices),
            "uncertified local selection",
        )
        goal = mission_registry.current(self.key.level, self.key.day)
        require(bool(goal.units), "unselected goal")
        goal.allocation(self.policy)
        # Bind implicit and explicit primary reads to the same receipt.
        if self.policy is None and goal.primary is not None:
            object.__setattr__(self, "policy", goal.primary)

    @property
    def signature(self):
        k = self.key
        return digest(
            [
                k.identity,
                k.environment,
                k.route,
                k.level,
                k.day,
                k.protocol,
                mission_registry.current(k.level, k.day).signature,
                self.policy,
                self.origin,
                [[q, str(v)] for q, v in self.choices],
            ]
        )

    def binding(self, card):
        require(card in dict(self.choices), "unregistered opening")
        return digest([self.signature, card])

    def carry(self, key, *, prior):
        # Keep the original bundles identified by ancestry, even when two of
        # them later own identical spells. The actual state transfers are checked
        # at every opening by the campaign adapter, not by this weighting step.
        require(
            isinstance(key, scores.Coordinate)
            and (key.identity, key.environment, key.route, key.protocol)
            == (
                self.key.identity,
                self.key.environment,
                self.key.route,
                self.key.protocol,
            )
            and (
                (key.day, key.level) == (self.key.day, self.key.level)
                or (self.key.day, self.key.level, key.day, key.level)
                == ("4E", 18, "4E", 19)
            )
            and prior == self.signature,
            "changed career or predecessor",
        )
        return Menu(
            key,
            digest(["carry", prior]),
            self.choices,
            self.policy
            if (key.level, key.day) == (self.key.level, self.key.day)
            else None,
        )


@dataclass(frozen=True)
class Observations:
    binding: str
    card: str
    party: tuple


def collect(menu, rotation, design, profiles, reserve, *, registered):
    """Review *every* same-party pair before combining. A single reserve
    roster is shared here only within that cell. Give separate careers
    or different reference conditions their own independently paired run.
    """
    require(type(menu) is Menu, "unknown task")
    goal = mission_registry.current(menu.key.level, menu.key.day)
    require(
        menu.policy == goal.primary, "control allocation cannot enter the primary day"
    )
    control = tuple(reserve)
    require(menu.signature == registered, "opening or evaluation policy changed")
    expected = dict(menu.choices)
    results = {}
    receipts = set()

    def visit(tree):
        if isinstance(tree, scores.repeats.Leaf):
            require(tree.receipt not in receipts, "reused participant outcome")
            receipts.add(tree.receipt)
            return
        require(isinstance(tree, scores.repeats.Node), "missing actual observation")
        for edge in tree.children:
            visit(edge.result)

    for series in profiles:
        require(
            type(series) is Observations
            and series.card in expected
            and series.binding == menu.binding(series.card)
            and series.card not in results
            and type(series.party) is tuple,
            "different task, route or repeated profile",
        )
        v = scores.measure(menu.key, rotation, design, series.party, control)
        for _, tree in series.party:
            visit(tree)
        results[series.card] = v
    require(
        expected.keys() == results.keys()
        and len({v.pairing for v in results.values()}) == 1,
        "incomplete or different starts",
    )

    def batch(i):
        return average(menu.choices, {k: q.batch[i] for k, q in results.items()})

    return scores.Measurement(
        menu.key, (batch(0), batch(1)), next(iter(results.values())).pairing
    )
