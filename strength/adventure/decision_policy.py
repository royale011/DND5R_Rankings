"""Choose from public party sheets. This module receives no DC, rolls or scenario."""

from __future__ import annotations

from functools import lru_cache
from fractions import Fraction as F
from typing import NamedTuple

from .chain_checks import expected
from .field_challenges import Check


class Plan(NamedTuple):
    seat: int
    skill: str
    aide: int | None
    check: Check


@lru_cache(32768)
def choose(menu, *, compare: bool, practised: bool, assist: bool = True):
    """A comparison habit and a reminder of the actual card are separate interventions.

    menu is ((skill_name, (four Check objects)), ...). The presence of a
    qualified aide assumes an authorised opportunity, proximity and an action.
    A quick leader consults the aide after picking the lead. Either way the
    actual roll always includes the real floor and non-stacking advantage.
    """
    if (
        not menu
        or any(type(b) is not bool for b in (compare, practised, assist))
        or len({name for name, _ in menu}) != len(menu)
    ):
        raise ValueError("need a unique menu and explicit decision conditions")
    options = []
    for name, team in menu:
        if len(team) != 4 or not all(isinstance(s, Check) and 1 <= s.floor <= 20 for s in team):
            raise ValueError("expected four actual seats")
        for seat, actual in enumerate(team):
            trained = next((i for i, s in enumerate(team) if assist and i != seat and s.trained), None)
            # The reminder affects anticipation only. It does not grant a new ability.
            forecast = actual if practised else Check(actual.modifier)
            joint = compare and trained is not None and not forecast.advantage and forecast.floor < 20
            priority = (expected(forecast, joint), not joint, -seat, name)
            # Once the lead is chosen, both routines can ask for legitimate help.
            aide = None if actual.advantage or actual.floor == 20 else trained
            options.append((priority, Plan(seat, name, aide, actual)))
    return max(options, key=lambda r: r[0])[1]


def boundaries(pairs):
    """Exact range over non-decreasing shares, for a fixed linear difference only.

    Each row is the pair of *already weighted* results under two fixed habits.
    The same share must be used for both arms of a comparison.
    """
    if len(pairs) != 4 or not all(len(r) == 2 and all(type(x) in (int, F) for x in r) for r in pairs):
        raise ValueError("four complete exact tiers required")
    return tuple(sum(F(row[int(i >= cut)]) for i, row in enumerate(pairs)) for cut in range(4, -1, -1))


def mix(extremes, shares):
    if len(extremes) != 5 or len(shares) != 4 or any(type(x) not in (int, F) for x in (*shares, *extremes)):
        raise ValueError("exact shares and outcomes required")
    a, b, c, d = shares
    if not 0 <= a <= b <= c <= d <= 1:
        raise ValueError("non-decreasing shares required")
    return sum(u * v for u, v in zip(extremes, (1 - d, d - c, c - b, b - a, a), strict=True))
