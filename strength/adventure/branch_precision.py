"""Precision of a bounded, paired opening mean. Do not feed individual leaves here.

One-sided mixtures using constant fractions of the maximum admissible
bet (Waudby-Smith & Ramdas, 2024, sec. 4). Under a common conditional
mean, each nonnegative process at the true value has expectation <=1
even at optional checks. Split the error probability between tails.
"""

from fractions import Fraction as F
from math import exp, fsum, log, sqrt
from statistics import variance

from .chain_catalog import require
from .repeated_scoring import paired_bounds

FRACTIONS = (0.025, 0.05, 0.1, 0.2, 0.4, 0.6, 0.8, 0.95)


def lower(obs, alpha):
    """Invert the monotone mixture by bisection; round outwards."""
    samples = tuple(float(o) for o in obs)
    require(
        0 < alpha < 1 and samples and all(0 <= x <= 1 for x in samples),
        "bounded observations required",
    )
    if not any(samples):
        return 0.0
    cutoff = log(len(FRACTIONS) / alpha)
    a, b = 0.0, 1.0
    for _ in range(44):
        mu = (a + b) / 2
        vals = [fsum(log(1 - g + g * x / mu) for x in samples) for g in FRACTIONS]
        peak = max(vals)
        if peak + log(fsum(exp(v - peak) for v in vals)) >= cutoff:
            a = mu
        else:
            b = mu
    return max(0.0, a - 1e-11)


def check(rows, error=F(1, 20)):
    raw = paired_bounds(rows)
    n = raw["n"]
    require(n >= 2 and 0 < error < 1, "precision requires paired replicates")
    # For any latent score X in [-1,1] bracketed by [L,U], E[L] <= E[X]
    # and E[1-U] <= E[1-X]. This stays conservative with unresolved leaves.
    lo = 200 * lower(((1 + r.low) / 2 for r in rows), float(error) / 2) - 100
    hi = 100 - 200 * lower(((1 - r.high) / 2 for r in rows), float(error) / 2)
    vals = [100 * r.confirmed for r in rows]
    point = sum(vals) / n
    a = 100 * raw["low"]
    b = 100 * raw["high"]
    # A separate reading on confirmed payments only. Not the latent outcome.
    observedLow = (
        200 * lower(((1 + r.confirmed) / 2 for r in rows), float(error) / 2) - 100
    )
    observedHigh = 100 - 200 * lower(
        ((1 - r.confirmed) / 2 for r in rows), float(error) / 2
    )
    require(lo <= a <= point <= b <= hi, "inconsistent interval")
    return {
        "n": n,
        "confirmed": point,
        "low": a,
        "high": b,
        "csLow": lo,
        "csHigh": hi,
        "observedLow": observedLow,
        "observedHigh": observedHigh,
        "se": sqrt(float(variance(vals)) / n),
        "open": raw["open"],
        "incomplete": sum(t.low != t.high for t in rows),
        "maxUnsettled": max(point - a, b - point),
        "maxError": max(float(point) - lo, hi - float(point)),
    }


def next_step(measure, tolerance, *, limit):
    require(
        tolerance > 0 and type(limit) is int and limit >= measure["n"],
        "invalid precision plan",
    )
    if measure["maxUnsettled"] > tolerance:
        return "repair"
    if measure["maxError"] <= tolerance:
        return "pending" if measure["incomplete"] else "precision"
    return "budget" if measure["n"] == limit else "sample"


def components(vectors):
    """Use complete paired vectors after exact dice have been integrated."""
    n = len(vectors)
    require(
        n >= 2 and len({len(v) for v in vectors}) == 1 and len(vectors[0]) >= 2,
        "unbalanced pilot",
    )
    r = len(vectors[0])
    within = sum(variance(row) for row in vectors) / n
    estimated = variance([sum(row) / r for row in vectors]) - within / r
    return estimated, within
