"""Level-first diagnostics for a variable number of days. No publication writes."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction as F
from math import isfinite
from typing import Mapping

from strength.contracts import LEVELS


@dataclass(frozen=True, slots=True)
class Day:
    level: int
    key: str
    book: str
    chain: str
    # One task can be tested at different legal levels. Reuse in the same level
    # or under a different label or field must not add weight.
    outcomes: tuple[str, ...]
    status: str = "candidate"

    def __post_init__(self):
        if type(self.level) is not int or not 1 <= self.level <= 20:
            raise ValueError("invalid level")
        if self.status not in ("candidate", "control", "reference", "measured"):
            raise ValueError("unreviewed status")
        if (
            type(self.outcomes) is not tuple
            or not self.outcomes
            or len(set(self.outcomes)) != len(self.outcomes)
        ):
            raise ValueError("missing or repeated outcome")
        if any(
            not isinstance(k, str) or not k.strip()
            for k in (self.key, self.book, self.chain, *self.outcomes)
        ):
            raise ValueError("empty identifier")


@dataclass(frozen=True, slots=True)
class Plan:
    tier: int
    levels: tuple[int, ...]
    cases: tuple[Day, ...]
    excluded: tuple[str, ...] = ()

    def __post_init__(self):
        if type(self.tier) is not int or not 1 <= self.tier <= len(LEVELS):
            raise ValueError("invalid tier")
        lo, hi = LEVELS[self.tier - 1]
        if (
            not self.levels
            or type(self.levels) is not tuple
            or any(type(l) is not int or not lo <= l <= hi for l in self.levels)
            or tuple(sorted(set(self.levels))) != self.levels
            or type(self.cases) is not tuple
            or type(self.excluded) is not tuple
        ):
            raise ValueError("invalid level panel")
        seen = set()
        chains = set()
        outcome_owners = {}
        terminals = set(self.excluded)
        for row in self.cases:
            if type(row) is not Day or row.level not in self.levels or row.status == "control":
                raise ValueError("non-primary condition")
            if (row.level, row.key) in seen or (row.level, row.book, row.chain) in chains:
                raise ValueError("duplicate task, retry or tactical variant")
            if terminals.intersection(row.outcomes):
                raise ValueError("duplicate outcome in level, other level or field")
            for outcome in row.outcomes:
                owner = (row.book, row.key, row.chain)
                if outcome_owners.setdefault(outcome, owner) != owner:
                    raise ValueError("outcome reused under another label")
            seen.add((row.level, row.key))
            chains.add((row.level, row.book, row.chain))

    @property
    def gaps(self):
        return tuple(l for l in self.levels if not any(x.level == l for x in self.cases))

    def allocation(self):
        """Reserve missing shares. Draft rows are for exposure analysis only."""
        by_level = defaultdict(list)
        for c in self.cases:
            by_level[c.level].append(c)
        return {
            (l, x.key): F(1, len(self.levels) * len(items)) for l, items in by_level.items() for x in items
        }

    def scenario(self, values: Mapping, *, diagnostic=False):
        """Combine paired margins, in percentage points. No imputation or extrapolation."""
        w = self.allocation()
        if self.gaps or set(values) != set(w):
            raise ValueError("incomplete schedule or outcomes")
        if any(d.status == "candidate" or (not diagnostic and d.status != "measured") for d in self.cases):
            raise ValueError("no result from a candidate or unmeasured day")
        if any(
            isinstance(v, bool) or not isinstance(v, (float, int, F)) or not isfinite(v) or abs(v) > 100
            for v in values.values()
        ):
            raise ValueError("invalid paired margin")
        return sum(F(str(values[k])) * mass for k, mass in w.items())

    def pair(self, rows):
        """One common plan for both parties and both batches. Take the difference within the pair."""
        expected = {(l, n, t, b) for l, n in self.allocation() for t in ("mixed", "bard") for b in (1, 2)}
        if set(rows) != expected:
            raise ValueError("missing team, batch or task")
        v = defaultdict(F)
        for (l, n, team, batch), r in rows.items():
            if (
                type(r) is not tuple
                or len(r) != 2
                or any(type(z) not in (float, int, F) or not isfinite(z) or not 0 <= z <= 100 for z in r)
            ):
                raise ValueError("incomplete or invalid percentage")
            v[l, n] += (F(str(r[0])) - F(str(r[1]))) / 4
        return self.scenario(v)

    def book_mass(self):
        weights = self.allocation()
        result = defaultdict(F)
        for r in self.cases:
            result[r.book] += weights[r.level, r.key]
        return dict(result)


def levels(tier):
    if type(tier) is not int or not 1 <= tier <= len(LEVELS):
        raise ValueError("wrong tier")
    a, b = LEVELS[tier - 1]
    return tuple(range(a, b + 1))
