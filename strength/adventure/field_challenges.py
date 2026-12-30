"""Conditional check distributions. Exact integer d20 counts, party assignment before rolls."""

from __future__ import annotations

from collections import defaultdict
from fractions import Fraction
from functools import lru_cache
from itertools import permutations, product
from math import prod
from typing import NamedTuple

TRACK = ("Acrobatics", "Athletics", "Investigation", "Nature", "Perception", "Survival")
GRAVES = ("Athletics", "Investigation", "Nature", "Perception", "Survival")
FIXED = ("Investigation", "Athletics", "Survival", "Nature")
SCHEDULES = tuple(p for p in permutations(TRACK, 4) if {"Nature", "Survival"} <= set(p))


class Check(NamedTuple):
    modifier: int
    floor: int = 1
    advantage: bool = False
    trained: bool = False


@lru_cache(maxsize=4096)
def probability(s, dc, die=0, help_action=False, attitude="plain"):
    """One optional bonus die. After-failure and pre-roll bonuses have different costs."""
    if (
        type(dc) is not int
        or not 1 <= s.floor <= 20
        or type(die) is not int
        or die not in (0, 4, 6, 8, 10, 12)
    ):
        raise ValueError("invalid threshold or die")
    if attitude not in ("plain", "friendly", "hostile"):
        raise ValueError("unknown Influence attitude")
    up = s.advantage or help_action or attitude == "friendly"
    down = attitude == "hostile"
    dice = 2 if up != down else 1
    total = 20**dice * max(1, die)
    bad = 0
    for bonus in range(1, die + 1) if die else (0,):
        low = dc - s.modifier - bonus - 1
        failed = min(20, low) if low >= s.floor else 0
        bad += 400 - (20 - failed) ** 2 if down and not up else failed**dice
    return Fraction(total - bad, total)


def passive(s):
    return 10 + s.modifier + 5 * int(s.advantage)


def miss_counts(ps):
    """Poisson-binomial mass indexed by number of failures."""
    counts = [1]
    for p in ps:
        if p < 0 or p > 1:
            raise ValueError("probability outside [0,1]")
        new = [0] * (len(counts) + 1)
        for j, mass in enumerate(counts):
            new[j] += mass * p
            new[j + 1] += mass * (1 - p)
        counts = new
    return tuple(counts)


def risk(ps):
    if len(ps) != 4:
        raise ValueError("four checks required")
    _, _, a, b, c = miss_counts(ps)
    return (a + b + c, 10 * a + 18 * b + 26 * c)


@lru_cache(maxsize=16384)
def assign(rows):
    """Forecast only. No actual DC, hidden curse, subsequent rolls or encounter features."""
    if len(rows) != 4 or any(len(row) != len(TRACK) for row in rows):
        raise ValueError("four complete menus required")
    # Rank by the expected raw damage, then incidence, then a stable skill name.
    # All forecasts use the same DC and ordinary d20 / advantage denominator.
    scaled = []
    for r in rows:
        if any(not 0 <= p <= 1 or (p * 400).denominator != 1 for p in r):
            raise ValueError("assignment expects d20/advantage only")
        scaled.append({k: int(p * 400) for k, p in zip(TRACK, r)})
    best = None
    for a, b, c, d in SCHEDULES:
        x, y, z, w = scaled[0][a], scaled[1][b], scaled[2][c], scaled[3][d]
        u0, u1, u2 = x * y, x * (400 - y) + y * (400 - x), (400 - x) * (400 - y)
        v0, v1, v2 = z * w, z * (400 - w) + w * (400 - z), (400 - z) * (400 - w)
        two = u2 * v0 + u1 * v1 + u0 * v2
        three = u2 * v1 + u1 * v2
        four = u2 * v2
        candidate = 10 * two + 18 * three + 26 * four, two + three + four, (a, b, c, d)
        if best is None or candidate < best:
            best = candidate
    return best[-1]


def plan(party):
    return assign(tuple(tuple(probability(s[k], 12) for k in TRACK) for s in party))


def role(party, menu, dc, operator=None, helpers=True, attitude="plain"):
    """Delegate one attempt to a party member. Help is optional and consumes a second role."""
    if operator is not None and operator not in range(4):
        raise ValueError("unknown operator")
    choices = []
    for i, skills in enumerate(party):
        if operator is not None and i != operator:
            continue
        for k in menu:
            h = next((j for j, a in enumerate(party) if j != i and helpers and a[k].trained), None)
            solo = probability(skills[k], dc, attitude=attitude)
            boosted = probability(skills[k], dc, help_action=h is not None, attitude=attitude)
            choices.append((boosted, int(boosted == solo), -i, k, h if boosted > solo else None))
    p, _, i, skill, helper = max(choices)
    return p, -i, skill, helper


def rescue(ps):
    """Rounds left after two successes. Four prior misses exhaust the penalty, not the search."""
    if len(ps) < 5 or not all(0 <= x <= 1 for x in ps):
        raise ValueError("need five valid check chances")
    result = {}
    for failures in range(4):
        # Exactly one success in the preceding n-1 trials, then success.
        result[6 - failures] = miss_counts(ps[: failures + 1])[failures] * ps[failures + 1]
    result[2] = 1 - sum(result.values())
    return result


def check_menu(skills, menu, dc):
    return max(menu, key=lambda k: probability(skills[k], dc))


def single_task(party, keys, dc, attitude="plain"):
    chances = [max(probability(s[k], dc, attitude=attitude) for k in keys) for s in party]
    return dict(
        person=chances[0],
        best=max(chances),
        help=role(party, keys, dc, attitude=attitude)[0],
        any=1 - prod(1 - p for p in chances),
    )


@lru_cache(maxsize=16384)
def stage(ps, faces):
    """One shared roll within the affected party. No damage stacking between table rows."""
    if len(ps) != 4 or len(faces) != 5:
        raise ValueError("invalid hazard table")
    result = defaultdict(Fraction)
    for n, mass in enumerate(miss_counts(ps)):
        if not mass:
            continue
        sides = faces[n]
        if not sides:
            result[0] += mass
        else:
            for face in range(1, sides + 1):
                result[face] += Fraction(mass, sides)
    return tuple(sorted(result.items()))


@lru_cache(maxsize=32768)
def _forest(tracks, speech, rift, hp):
    first = stage(tracks, (0, 0, 4, 8, 12))
    second = stage(speech, (0, 0, 4, 8, 8))
    # Shared damage, capped at the first downed member. Later tasks cannot be
    # silently resolved with a restored team. Continue only on the live branch.
    incoming = {0: Fraction(1)}
    stopped = expected = drop = Fraction(0)
    for table in (first, second):
        next_live = defaultdict(Fraction)
        for (lost, pr), (roll, mass) in product(incoming.items(), table):
            joint = pr * mass
            expected += 4 * roll * joint
            if lost + roll >= min(hp):
                stopped += joint
            else:
                next_live[lost + roll] += joint
        incoming = next_live
    crossing = sum((1 - p) * Fraction(7, 2) for p in rift)
    for lost, mass in incoming.items():
        expected += crossing * mass
        survival = prod(1 - (1 - p) * Fraction(max(0, 7 - (h - lost)), 6) for p, h in zip(rift, hp))
        drop += mass * (1 - survival)
    if sum(incoming.values()) + stopped != 1:
        raise ArithmeticError("lost probability mass")
    return dict(
        earlyStop=stopped,
        anyDown=stopped + drop,
        raw=expected,
        unhurt=incoming.get(0, 0) * prod(rift),
        tracking=risk(tracks)[0],
    )


def forest(party, hp, assignment, dc=12, *, truthful=True, auto=None, track_bonus=None):
    if assignment not in SCHEDULES or dc not in (12, 14) or len(hp) != 4 or min(hp) <= 0:
        raise ValueError("unbound or illegal forest start")
    if auto is not None and (type(auto) is not int or auto not in range(4)):
        raise ValueError("unbound automatic success")
    tracks = tuple(
        Fraction(1) if auto == i else probability(s[k], dc, (track_bonus or {}).get(i, 0))
        for i, (s, k) in enumerate(zip(party, assignment))
    )
    speech = tuple(probability(s["Persuasion" if truthful else "Deception"], 10) for s in party)
    rift = tuple(max(probability(s[k], 10) for k in ("Athletics", "Acrobatics")) for s in party)
    return _forest(tracks, speech, rift, hp)
