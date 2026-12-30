"""Finite policy comparisons. The planner must never import this module."""

from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from hashlib import shake_256
from math import isfinite

from .field_profiles import require


@dataclass(frozen=True)
class Point:
    """All quantities are totals over the same complete list of paired openings.
    Work is in half-points. Costs are debits by (member, native slot rank).
    Safety is counted before rounding. No averaging over policies.
    """

    count: int
    work: int
    safe: int
    dead: int
    costs: tuple[int, ...] = ()

    def __post_init__(self):
        require(
            type(self.costs) is tuple
            and all(
                type(x) is int and x >= 0
                for x in (self.work, self.count, self.safe, self.dead, *self.costs)
            ),
            "invalid result",
        )
        require(
            self.count > 0
            and self.work <= 200 * self.count
            and self.safe <= self.count
            and self.dead <= 4 * (self.count - self.safe),
            "invalid denominator or crew",
        )

    def reading(self, axis):
        require(axis in ("task", "safety"), "unknown objective")
        return (
            Fraction(self.work, 2 * self.count)
            if axis == "task"
            else Fraction(100 * self.safe, self.count)
        )


def dominates(a, b, resources=False):
    require(
        a.count == b.count and len(a.costs) == len(b.costs),
        "different opportunities or resource schemas",
    )
    if a.work < b.work or a.safe < b.safe:
        return False
    if resources:
        if a.dead > b.dead or any(x > y for x, y in zip(a.costs, b.costs, strict=True)):
            return False
        if a.dead < b.dead or a.costs != b.costs:
            return True
    return a.work > b.work or a.safe > b.safe


def frontier(rows, resources=False):
    """Keep all ties. Never drop an actual primary run from the score table."""
    require(rows, "no eligible plans")
    return {
        k: tuple(other for other, p in rows.items() if dominates(p, q, resources))
        for k, q in rows.items()
    }


def select(rows, axis, floor, preference):
    """Descriptive discrete envelope at a common floor, for independent validation.
    No mixing, no interpolation and no extrapolation below a missing floor.
    """
    require(
        type(floor) is int and 0 <= floor <= 100 and axis in ("task", "safety"),
        "invalid floor",
    )
    require(
        rows and set(preference) == set(rows) and len(preference) == len(rows),
        "different menu",
    )
    require(len({p.count for p in rows.values()}) == 1, "different denominators")
    eligible = [k for k in preference if rows[k].reading(axis) >= floor]
    if not eligible:
        return None
    # Same deterministic tie-break on both sides: use the constraint value
    # after the other objective; preserve registration order on an exact tie.
    return max(
        eligible,
        key=lambda k: (
            (rows[k].safe, rows[k].work)
            if axis == "task"
            else (rows[k].work, rows[k].safe)
        ),
    )


def transfer(calibration, panels, axis, floor, preference):
    plan = select(calibration, axis, floor, preference)
    require(
        panels and all(set(m) == set(calibration) for m in panels),
        "different validation menu",
    )
    if plan is None:
        return None, "missing"
    return plan, (
        "met"
        if all(panel[plan].reading(axis) >= floor for panel in panels)
        else "missed"
    )


@lru_cache(maxsize=3)
def _resamples(n, count):
    # Shared index arrays are held fixed across all components and both teams.
    # Each fresh block has a power-of-two size. No modulo bias or unpaired draw.
    require(
        type(n) is int
        and n in (16, 32, 64, 128, 256)
        and type(count) is int
        and 200 <= count <= 10000,
        "unregistered panel",
    )
    data = shake_256(f"pareto/pairs/v1/{n}".encode()).digest(n * count)
    return tuple(bytes(b % n for b in data[i : i + n]) for i in range(0, len(data), n))


@lru_cache(maxsize=1024)
def paired_band(delta, count=2000):
    """Paired percentile bootstrap of the mean difference for one fixed contrast.
    The input is an ordered tuple of per-opening differences. Constant observations
    do not provide an estimate of sampling spread.
    """
    require(
        delta and all(type(x) in (int, float) and isfinite(x) for x in delta),
        "incomplete pair",
    )
    n = len(delta)
    rows = _resamples(n, count)
    if len(set(delta)) == 1:
        return None, None
    draws = sorted(sum(map(delta.__getitem__, idx)) for idx in rows)
    return draws[count // 40 - 1] / n, draws[count - count // 40] / n
