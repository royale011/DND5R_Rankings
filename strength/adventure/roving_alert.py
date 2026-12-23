"""Optional checks in Dead in Thay, pp. 113–115. A table entry is not a combat result."""

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from itertools import product

from .chain_catalog import require
from .validation import digest

TYPES = ("none", "minor", "legion", "thayan", "sector", "special")
POLICIES = ("vacant", "once", "each")


@dataclass(frozen=True)
class Occasion:
    # Supply one resolved group transition, NOT a list of its individual footfalls.
    # A separate alarm elsewhere uses a different location and an independent id.
    group: str
    identifier: str
    at: int
    origin: str
    zone: str
    before: int
    alert: int
    cleared: bool
    blocking: tuple[str, ...] = ()

    def __post_init__(self):
        require(
            all(
                isinstance(x, str) and x
                for x in (
                    self.group,
                    self.identifier,
                    self.origin,
                    self.zone,
                    *self.blocking,
                )
            )
            and all(
                type(x) is int and x >= 0 for x in (self.at, self.before, self.alert)
            )
            and type(self.cleared) is bool
            and len(set(self.blocking)) == len(self.blocking),
            "bad encounter occasion",
        )

    @property
    def reasons(self):
        crossed = self.origin != self.zone
        return tuple(
            tag
            for tag, applies in [
                ("reentry", crossed and self.cleared),
                ("high", crossed and self.alert >= 6),
                ("rise", self.alert > self.before),
            ]
            if applies
        )

    def rolls(self, rule):
        require(rule in POLICIES, "unknown ruling")
        if not self.reasons or rule == "vacant" and self.blocking:
            return 0
        return len(self.reasons) if rule == "each" else 1


def check_sequence(events):
    # Already-resolved contact must not be counted twice under the same name.
    events = tuple(events)
    seen = set()
    last = -1
    for e in events:
        key = (e.group, e.identifier)
        require(e.at >= last and key not in seen, "duplicate or reversed encounter")
        seen.add(key)
        last = e.at
    return tuple(sum(e.rolls(rule) for e in events) for rule in POLICIES)


def kind(total):
    require(type(total) is int and total >= 2, "invalid table")
    for tag, limit in zip(TYPES[:-1], (3, 5, 7, 8, 10), strict=True):
        if total <= limit:
            return tag
    return "special"


def frequencies(level):
    require(type(level) is int and level >= 0, "invalid level")
    return Counter(kind(level + i + j) for i, j in product(range(1, 5), repeat=2))


def draw(e, level, seed, index=0):
    # The first table roll is shared by the three rulings. Skipping it never
    # shifts a later encounter, an initiative roll, or an attack.
    require(type(index) is int and 0 <= index < len(e.reasons), "unearned roll")

    def d4(i):
        scope = [e.group, e.identifier, index + 1]
        return 1 + int(digest(["2E/roam/v1", level, seed, *scope, i])[:8], 16) % 4

    a, b, sub = d4(0), d4(1), d4(2)
    t = kind(e.alert + a + b)
    # No invented substitutes for an inapplicable result. More than one
    # independent party or any unsupported outcome still needs resolution.
    detail = t
    if t == "minor":
        detail = ("escort", "Wight", "Wight", "undead")[sub - 1]
    if t == "legion":
        detail = ("Gnoll", "link", "Orc", "Troll")[sub - 1]
    return dict(
        a=a,
        b=b,
        kind=t,
        sub=sub if t in ("minor", "legion") else None,
        detail=detail,
        count=d4(4) + d4(5)
        if detail in ("Gnoll", "Orc")
        else 1
        if detail in ("Wight", "Troll")
        else None,
    )


def describe(e):
    out = dict(
        group=e.group,
        id=e.identifier,
        at=e.at,
        origin=e.origin,
        zone=e.zone,
        before=e.before,
        alert=e.alert,
        causes=" ".join(e.reasons),
        present=" ".join(e.blocking),
    )
    odds = frequencies(e.alert)
    for k in TYPES:
        out[k] = odds[k]
    for rule in POLICIES:
        n = e.rolls(rule)
        out[rule] = n
        out[rule + "Nonempty"] = str(1 - Fraction(odds["none"], 16) ** n)
        out[rule + "Expected"] = str(n * (1 - Fraction(odds["none"], 16)))
    return out


def edges():
    # Synthetic threshold cases, not additional openings.
    for old, new in ((0, 0), (0, 1), (5, 6), (6, 6)):
        for blocked in ((), ("post-A", "post-B")):
            yield describe(
                Occasion(
                    "party",
                    "g31-g33",
                    14412,
                    "hall",
                    "outpost",
                    old,
                    new,
                    True,
                    blocked,
                )
            )
    yield describe(Occasion("party", "31-32", 14412, "hall", "hall", 6, 6, True))
    yield describe(Occasion("party", "32-rest", 14412, "hall", "hall", 0, 1, True))
