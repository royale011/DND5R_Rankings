"""Prior decisions are made without a secret identity, an initiative roll or a score."""

import itertools
from dataclasses import dataclass
from enum import Enum

from strength.adventure.chain_catalog import require
from strength.adventure.grid_policy import MODES, consistent


class Custody(str, Enum):
    RETIRE = "retire"  # Wizards examine it, party leaves.
    WATCH = "watch"  # A PC remains at the desk.
    KEEP = "keep"  # Keep the rod in hand.
    OVERSEE = "oversee"  # Others left, the observer has not taken custody.
    SPLIT = "split"  # The other members are actually away looking for Malaina.


@dataclass(frozen=True)
class Intent:
    plan: Custody
    custodian: int
    suspects: bool = False
    alerted: bool = False

    def __post_init__(self):
        require(
            type(self.plan) is Custody
            and type(self.custodian) is int
            and self.custodian in range(4)
            and type(self.suspects) is bool
            and type(self.alerted) is bool,
            "unverified guard",
        )

    @property
    def holds(self):
        return self.plan in (Custody.KEEP, Custody.SPLIT)

    @property
    def owner(self):
        return self.custodian if self.holds else "desk"

    @property
    def present(self):
        if self.plan == Custody.RETIRE:
            return ()
        if self.plan in (Custody.SPLIT, Custody.OVERSEE):
            return (self.custodian,)
        return tuple(range(4))


def opening(choice, *, observed_post, attempts_anyway=False):
    """4E.18 only, not a generative model of a DM. A visible guard can defer the attempt."""
    require(
        type(observed_post) is bool and type(attempts_anyway) is bool,
        "supply the enemy observation",
    )
    if choice.plan == Custody.RETIRE:
        require(not observed_post, "no watchers at the desk")
        return "printed-theft"
    if observed_post and not attempts_anyway:
        return "waiting"
    return "contest"


@dataclass(frozen=True)
class Watch:
    hp: int
    started: int
    ended: int
    interruptions: tuple[tuple[int, str], ...] = ()

    def finishes(self):
        require(
            all(type(v) is int and v >= 0 for v in (self.hp, self.started, self.ended))
            and self.started <= self.ended
            and isinstance(self.interruptions, tuple),
            "invalid rest",
        )
        if not self.hp or self.ended < self.started + 3600:
            return False
        for at, act in self.interruptions:
            require(
                type(at) is int
                and self.started <= at <= self.ended
                and act
                in (
                    "initiative",
                    "hurt",
                    "slot-spell",
                    "noncantrip",
                    "stand-watch",
                    "cantrip",
                    "reading",
                    "conversation",
                    "travel",
                ),
                "unknown clock",
            )
            if (
                act not in ("stand-watch", "cantrip", "reading", "conversation")
                and at < self.started + 3600
            ):
                return False
        return True


# Map 2.1. One open, predeclared path on the ground floor from the S3 desk
# to the dais. It is NOT an exhaustive path search. Coordinates are in five-foot cells.
KAS = (4, 1)
DESK = (5, 1)
POSTS = ((4, 2), (4, 0), (3, 0), (5, 2))
PATH = (
    KAS,
    (3, 1),
    (2, 2),
    (1, 2),
    (0, 2),
    (-1, 2),
    (-2, 2),
    (-3, 3),
    (-4, 4),
    (-5, 5),
    (-6, 6),
    (-7, 6),
)
BLOCKED = frozenset({(0, 0), (0, 4), (-4, 1), (-4, 2), (-2, 4), DESK})


def distance(mode, a, b):
    require(mode in MODES, "wrong grid")
    x, y = sorted(abs(u - v) for u, v in zip(a, b, strict=True))
    return 5 * (y + (x // 2 if mode == "alternating" else 0))


def walk(mode, points=PATH):
    require(
        mode in MODES and len(points) > 1 and set(points).isdisjoint(BLOCKED),
        "unknown route",
    )
    cost = 0
    diagonal = False
    rows = []
    for a, b in itertools.pairwise(points):
        dx, dy = (abs(x - y) for x, y in zip(a, b, strict=True))
        require(max(dx, dy) == 1, "skipped square")
        diag = dx == dy == 1
        if diag:
            require(not ({(a[0], b[1]), (b[0], a[1])} <= BLOCKED), "corner")
        cost += 10 if mode == "alternating" and diagonal and diag else 5
        diagonal ^= diag
        rows.append(cost)
    return rows


def geometry(mode):
    require(
        len(set(POSTS)) == 4
        and not set(POSTS) & set(PATH)
        and not set(POSTS) & BLOCKED,
        "occupied",
    )
    costs = walk(mode)
    for index, p in enumerate(PATH[1:]):
        consistent(distance(mode, KAS, p) == costs[index], "inconsistent path")
        for stand in POSTS:
            consistent(
                distance(mode, stand, p) == distance(mode, p, stand), "asymmetry"
            )
    consistent(
        all(distance(mode, stand, KAS) == 5 for stand in POSTS), "unreachable threat"
    )
    return costs


def clear(a, b, *, strict=False):
    # Open centre-line in the chosen S3–S2 lane. Reject cells even if
    # a line merely grazes a solid fixture. No range is inferred here.
    from fractions import Fraction as F

    for x, y in BLOCKED - {DESK} if strict else {(0, 0), (0, 4)}:
        enter, leave = F(0), F(1)
        for old, new, centre in zip(a, b, (x, y), strict=True):
            if old == new:
                if centre != old:
                    enter, leave = 1, 0
                    break
                continue
            lo, hi = sorted(F(2 * (centre - old) + s, 2 * (new - old)) for s in (-1, 1))
            enter = max(enter, lo)
            leave = min(leave, hi)
        if enter <= leave:
            return False
    return True
