"""Frozen overall display policy. Only continuous scores enter the percentiles and the EX test."""

from __future__ import annotations

from bisect import bisect_right
from math import isfinite

from tools.ranking_scale import MANIFEST
from .percentiles import REFERENCE_ID, official_position

POLICY = MANIFEST["overall_bands"]
ORDER = tuple(POLICY["ascending"])
CUTS = tuple(
    tuple(n / POLICY["percentile_cut_denominator"] for n in row)
    for row in POLICY["percentile_cut_numerators"]
)
EX = tuple(POLICY["ex_from"])
if MANIFEST["percentile_table"]["reference"] != REFERENCE_ID:
    raise ValueError("Mismatched official reference for overall bands")


def band_at(tier: int, score: float, percentile: float, *, ex=None) -> str:
    if not isfinite(percentile) or not 0 <= percentile <= 100:
        raise ValueError("Invalid position")
    if tier not in (1, 2, 3, 4) or not isfinite(score) or not 0 <= score <= 70:
        raise ValueError(("Invalid tier or continuous score", tier, score))
    if score >= (EX[tier - 1] if ex is None else ex):
        return "EX"
    # All official members have positive mass. P=0 means strictly below the minimum.
    if percentile == 0:
        return POLICY["below_reference"]
    return ORDER[1 + bisect_right(CUTS[tier - 1], percentile)]


def band(tier: int, score: float) -> str:
    if tier not in (1, 2, 3, 4):
        raise ValueError("Invalid tier")
    return band_at(tier, score, official_position(tier, score))


def label(tier, score, pair=None, *, provisional=False):
    """A boundary flag is a separate observation, never a tiebreak or a deduction."""
    main = band(tier, score)
    if pair is None:
        return main + "（待复核）" if provisional and main == "EX" else main
    from .batch_review import Review

    measured = isinstance(pair, Review)
    if measured and pair.tier != tier:
        raise ValueError("Wrong batch tier")
    a, b = pair.scores if measured else pair
    if not min(a, b) - 1e-8 <= score <= max(a, b) + 1e-8:
        raise ValueError("The two observations do not bracket this score")
    # The signed table and the ranking always carry a single unqualified grade.
    return main


def order_key(result):
    end = result.primary
    return (-ORDER.index(band(result.tier, end.continuous)), -end.continuous, -end.net_pp, result.subject.key)


def display(result, pairs):
    return label(result.tier, result.primary.continuous, pairs.get((result.subject.key, result.tier)))


def calibration(rows):
    """Reproduce the initial EX threshold from this tier's public same-book subclass sample only."""
    from math import ceil

    top, *others = sorted(
        rows, key=lambda item: (-item[0].primary.continuous, -item[0].primary.net_pp, item[0].subject.key)
    )
    rest = max(max(pair) for _, pair in others)
    separated = min(top[1]) - rest >= 1
    ceiling = rest if separated else max(rest, max(top[1]))
    return ceil((ceiling + 1) * 2) / 2
