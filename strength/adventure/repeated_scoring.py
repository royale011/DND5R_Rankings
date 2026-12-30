"""Equal mass per paired opening, with a finite tree of exact or sampled branches.

Scores are fractions of ONE adventure day. A leaf with unknown payoffs is
an interval, never a zero. An extra path is not an additional party or build.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction as F

from strength.contracts import ENVIRONMENTS, TEAMS, Term

from . import marginal
from .chain_catalog import require

VERSION = "paired-day-tree-v1"


def text(x):
    return type(x) is str and bool(x.strip())


def unit(x):
    require(type(x) in (int, F) and 0 <= x <= 1, "expected an exact probability")
    return F(x)


@dataclass(frozen=True)
class Site:
    """An exact outcome table or a fixed number of iid continuations."""

    name: str
    mode: str
    probabilities: tuple[F, ...]

    def __post_init__(self):
        require(
            text(self.name) and self.mode in ("exact", "sample"),
            "unregistered branch kind",
        )
        require(
            type(self.probabilities) is tuple
            and self.probabilities
            and all(unit(p) > 0 for p in self.probabilities)
            and sum(self.probabilities) == 1,
            "branch masses",
        )
        if self.mode == "sample":
            require(
                len(set(self.probabilities)) == 1, "samples must be equally weighted"
            )

    @classmethod
    def repeat(cls, name, n):
        require(type(n) is int and n >= 1, "invalid sample count")
        return cls(name, "sample", (F(1, n),) * n)


@dataclass(frozen=True)
class Leaf:
    receipt: str
    low: F
    high: F
    rank_eligible: bool = False

    def __post_init__(self):
        require(type(self.rank_eligible) is bool, "eligibility must be explicit")
        require(
            text(self.receipt) and unit(self.low) <= unit(self.high),
            "inverted or missing evidence",
        )


@dataclass(frozen=True)
class Edge:
    index: int
    origin: str
    result: Leaf | Node


@dataclass(frozen=True)
class Node:
    site: str
    children: tuple[Edge, ...]


@dataclass(frozen=True)
class Design:
    sites: tuple[Site, ...]

    def __post_init__(self):
        require(
            type(self.sites) is tuple
            and all(isinstance(t, Site) for t in self.sites)
            and len({s.name for s in self.sites}) == len(self.sites),
            "duplicate or invalid branch rule",
        )

    def collapse(self, tree, *, formal=False):
        rules = {s.name: s for s in self.sites}
        receipts = set()

        def resolve(item, used):
            if isinstance(item, Leaf):
                require(
                    not formal or item.rank_eligible,
                    "diagnostic leaf cannot enter a score",
                )
                require(item.receipt not in receipts, "duplicate terminal receipt")
                receipts.add(item.receipt)
                return F(item.low), F(item.high)
            require(
                isinstance(item, Node) and item.site in rules and item.site not in used,
                "unregistered or repeated site on a path",
            )
            rule = rules[item.site]
            require(
                type(item.children) is tuple
                and len(item.children) == len(rule.probabilities)
                and all(
                    isinstance(e, Edge) and type(e.index) is int and text(e.origin)
                    for e in item.children
                )
                and {e.index for e in item.children} == set(range(len(item.children))),
                "missing or duplicate branch",
            )
            require(
                len({e.origin for e in item.children}) == 1, "different initial states"
            )
            lo = hi = F(0)
            for edge in item.children:
                a, b = resolve(edge.result, used | {item.site})
                lo += rule.probabilities[edge.index] * a
                hi += rule.probabilities[edge.index] * b
            return lo, hi

        return resolve(tree, set())


@dataclass(frozen=True)
class Pair:
    seed: int
    own: Leaf | Node
    ref: Leaf | Node


@dataclass(frozen=True)
class Opening:
    seed: int
    own: tuple[F, F]
    ref: tuple[F, F]

    @property
    def confirmed(self):
        return self.own[0] - self.ref[0]

    @property
    def low(self):
        return self.own[0] - self.ref[1]

    @property
    def high(self):
        return self.own[1] - self.ref[0]


def cohort(design, expected, pairs, *, formal=False):
    ids = tuple(expected)
    require(
        ids
        and all(type(i) is int and 0 <= i < 2**32 for i in ids)
        and len(set(ids)) == len(ids),
        "invalid opening manifest",
    )
    rows = {}
    for p in pairs:
        require(
            isinstance(p, Pair) and type(p.seed) is int and p.seed not in rows,
            "duplicate or invalid opening",
        )
        rows[p.seed] = Opening(
            p.seed,
            design.collapse(p.own, formal=formal),
            design.collapse(p.ref, formal=formal),
        )
    require(set(rows) == set(ids), "missing seat or unexpected opening")
    return tuple(rows[s] for s in ids)


def paired_bounds(rows):
    return marginal.contrast(
        [(r.seed, *r.ref) for r in rows], [(r.seed, *r.own) for r in rows]
    )


@dataclass(frozen=True)
class Enrollment:
    """One frozen scoring coordinate and disjoint A/B confirmation sets."""

    coordinate: tuple[str, int, str, str, str]
    protocol: str
    design: Design
    batches: tuple[tuple[int, ...], tuple[int, ...]]
    pilot: tuple[int, ...] = ()

    def __post_init__(self):
        require(
            type(self.coordinate) is tuple and len(self.coordinate) == 5,
            "incomplete coordinate",
        )
        who, level, env, team, day = self.coordinate
        require(
            text(who)
            and type(level) is int
            and 1 <= level <= 20
            and env in ENVIRONMENTS
            and team in TEAMS
            and text(day)
            and text(self.protocol)
            and isinstance(self.design, Design),
            "scoring cell",
        )
        require(
            type(self.batches) is tuple
            and len(self.batches) == 2
            and all(type(g) is tuple for g in self.batches)
            and len(self.batches[0]) == len(self.batches[1]) > 0
            and type(self.pilot) is tuple,
            "two balanced batches",
        )
        seeds = self.batches[0] + self.batches[1] + self.pilot
        require(
            all(type(s) is int and 0 <= s < 2**32 for s in seeds)
            and len(set(seeds)) == len(seeds),
            "nonindependent opening or pilot reuse",
        )

    def estimate(self, observations):
        rows = cohort(
            self.design, self.batches[0] + self.batches[1], observations, formal=True
        )
        return rows, paired_bounds(rows)


def day_terms(slot, template, results: Mapping):
    """Return an entire 'days' domain for the existing Replayed evaluator.

    Inputs come from the caller's reviewed release, never a local research
    table. Do not replace one of five weights with a count of terminal leaves.
    """
    require(type(slot) is tuple and len(slot) == 4, "scoring slot")
    require(
        template
        and all(isinstance(t, Term) and t.group == "days" for t in template)
        and {t.term_id for t in template} == set(results)
        and len(results) == len(template),
        "incomplete day domain",
    )
    computed = []
    for old in template:
        plan, observations = results[old.term_id]
        require(
            isinstance(plan, Enrollment) and plan.coordinate == (*slot, old.term_id),
            "wrong scoring coordinate",
        )
        _, bound = plan.estimate(observations)
        require(
            bound["low"] == bound["high"],
            "unresolved delivery cannot be promoted to a point",
        )
        computed.append(
            Term(old.term_id, "days", float(100 * bound["low"]), old.default_weight)
        )
    return tuple(computed)
