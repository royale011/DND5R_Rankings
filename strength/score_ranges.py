"""Closed bounds for a full career. Keep the legacy scalar release unmodified."""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
from math import isfinite

from . import bands, percentiles
from .contracts import ENVIRONMENTS, LEVELS
from .scale import Calibration

TOLERANCE = F(1, 10**10)
PENDING = "并列待定"


def check(condition, why):
    if not condition:
        raise ValueError(why)


def exact(value):
    check(
        type(value) in (F, int) or type(value) is float and isfinite(value),
        "expected finite amount",
    )
    return F(str(value)) if type(value) is float else F(value)


@dataclass(frozen=True)
class Span:
    low: F
    high: F

    def __post_init__(self):
        for k in ("low", "high"):
            object.__setattr__(self, k, exact(getattr(self, k)))
        check(self.low <= self.high, "inverted range")

    @classmethod
    def point(cls, n):
        return cls(n, n)

    def __add__(self, other):
        if not isinstance(other, Span):
            return NotImplemented
        return Span(self.low + other.low, self.high + other.high)

    def __sub__(self, other):
        if not isinstance(other, Span):
            return NotImplemented
        return Span(self.low - other.high, self.high - other.low)

    def scale(self, weight):
        q = exact(weight)
        check(q >= 0, "negative weight")
        return Span(self.low * q, self.high * q)

    def display(self, places=3):
        check(type(places) is int and 0 <= places <= 9, "invalid scale")
        scale = 10**places
        if self.low == self.high:
            return f"{float(self.low):.{places}f}"
        # Outward only, including two values rounding to the same number.
        left = self.low * scale // 1
        right = -((-self.high * scale) // 1)
        return f"{left / scale:.{places}f}–{right / scale:.{places}f}"

    def versus(self, other):
        if self.low > other.high:
            return "高于"
        if self.high < other.low:
            return "低于"
        if self.low == self.high == other.low == other.high:
            return "同分并列"
        return PENDING


def eligible_levels(cap):
    check(type(cap) is int and 1 <= cap <= 20, "invalid publication cap")
    return {
        t: min(cap, end) - start + 1
        for t, (start, end) in enumerate(LEVELS, 1)
        if cap >= start
    }


def project(net, curve):
    check(
        isinstance(net, Span)
        and isinstance(curve, Calibration)
        and isfinite(curve.slope)
        and curve.slope > 0
        and curve.step > 0
        and curve.maximum == 70,
        "unverified calibration",
    )
    return Span(*(curve.project(float(x))[1] for x in (net.low, net.high)))


@dataclass(frozen=True)
class Reading:
    tier: int
    score: Span
    choices: tuple[tuple[str, Span], ...]
    percentile: Span
    grade: str | None

    @property
    def environment(self):
        return self.choices[0][0] if len(self.choices) == 1 else None

    def public(self):
        return {
            "综合分": self.score.display(),
            "官方同阶 P": "P" + self.percentile.display(1),
            "综合档位": self.grade or "待定",
            "环境": (
                {"standard": "标准", "setting": "设定加权"}.get(
                    self.environment, "待定"
                )
            ),
        }


def describe(tier, options):
    check(
        type(tier) is int
        and 1 <= tier <= 4
        and options
        and set(options) <= set(ENVIRONMENTS)
        and all(
            isinstance(r, Span) and 0 <= r.low <= r.high <= 70 for r in options.values()
        ),
        "unverified score range",
    )
    span = Span(
        min(r.low for r in options.values()), max(r.high for r in options.values())
    )
    ends = tuple(map(float, (span.low, span.high)))
    limits = Span(*(percentiles.official_position(tier, n) for n in ends))
    values = tuple(bands.band(tier, x) for x in ends)
    mark = values[0] if values[0] == values[1] else None
    return Reading(
        tier,
        span,
        tuple((env, options[env]) for env in ENVIRONMENTS if env in options),
        limits,
        mark,
    )


def choose(cap, projected):
    """Project the feasible standard/setting choices using a whole-career test.

    Inputs are outer bounds. Conditioning on a winning environment cannot
    shrink them past an attainable score. For the strict setting win use the
    closure at exact equality, never assert a grade on an excluded endpoint.
    """
    counts = eligible_levels(cap)
    check(
        set(projected) == set(ENVIRONMENTS)
        and all(set(v) == set(counts) for v in projected.values()),
        "not the whole career",
    )
    check(
        all(
            type(k) is int and isinstance(v, Span) and 0 <= v.low <= v.high <= 70
            for row in projected.values()
            for k, v in row.items()
        ),
        "invalid calibrated score",
    )
    totals = {
        e: sum((x[t].scale(n) for t, n in counts.items()), Span.point(0))
        for e, x in projected.items()
    }
    standard, setting = ENVIRONMENTS
    slack = cap * TOLERANCE
    active = {}
    if totals[standard].high + slack >= totals[setting].low:
        active[standard] = totals[setting].low - slack
    if totals[setting].high > totals[standard].low + slack:
        active[setting] = totals[standard].low + slack
    results = {}
    for t, n in counts.items():
        viable = {}
        for e, threshold in active.items():
            v = projected[e][t]
            others = totals[e].high - n * v.high
            viable[e] = Span(max(v.low, (threshold - others) / n), v.high)
        results[t] = describe(t, viable)
    return results


def career(cap, net, curves):
    counts = eligible_levels(cap)
    check(
        set(net) == set(ENVIRONMENTS)
        and all(set(v) == set(counts) for v in net.values())
        and counts.keys() <= curves.keys(),
        "missing tier or environment",
    )
    return choose(
        cap,
        {
            env: {t: project(rows[t], curves[t]) for t in counts}
            for env, rows in net.items()
        },
    )


@dataclass(frozen=True)
class Standing:
    first: int
    last: int
    unresolved: int
    equal: int

    @property
    def label(self):
        if self.unresolved:
            return PENDING
        return "同分并列" if self.equal else "已区分"


def standings(values):
    """Only strict separation establishes order. Overlap is not transitive."""
    check(
        values
        and all(
            type(k) is str and k and isinstance(v, Span) for k, v in values.items()
        ),
        "expected one keyed cohort",
    )
    starts = sorted(r.low for r in values.values())
    stops = sorted(r.high for r in values.values())
    exact_ties = Counter(r.low for r in values.values() if r.low == r.high)
    n = len(values)
    positions = {}
    for name, band in values.items():
        ahead = n - bisect_right(starts, band.high)
        behind = bisect_left(stops, band.low)
        same = exact_ties[band.low] - 1 if band.low == band.high else 0
        uncertain = n - behind - ahead - same - 1
        positions[name] = Standing(ahead + 1, ahead + 1 + uncertain, uncertain, same)
    return positions
