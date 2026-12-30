"""Empirical filters for paired finite panels. Never certify a grade or an unresolved outcome."""

import json
from fractions import Fraction as F
from math import sqrt
from pathlib import Path
from statistics import fmean, stdev

from strength.adventure.chain_catalog import require
from strength.storage import checksum

DESIGN = Path(__file__).with_name("design.json")
require(
    checksum(DESIGN)
    == "3fb350052a43ef98ea4188929c92535d4f64450423330c54651bde045b805e35",
    "different protocol",
)
RULES = json.loads(DESIGN.read_bytes())


def radius(values, nmax, previous=None, replicas=()):
    # Neither a confidence sequence nor a probabilistic error guarantee.
    n = len(values)
    require(2 <= n <= nmax, "missing paired units")
    if n == nmax:
        return 0.0
    sd = stdev(values)
    if sd == 0:
        return float("inf")
    spread = RULES["spread"] * sd / sqrt(n) * sqrt((nmax - n) / (nmax - 1))
    change = abs(fmean(values) - previous) if previous is not None else 0.0
    gap = (max(replicas) - min(replicas)) / 2 if replicas else 0.0
    return max(change, spread, gap)


def decision(slices, *, ceiling, nmax, prior=None, protect_zero=True):
    require(len(slices) == 2 and len(slices[0]) == len(slices[1]), "unpaired waves")
    xs = [float(p) for p in (*slices[0], *slices[1])]
    point = fmean(xs)
    n = len(xs)
    r = radius(xs, nmax, prior, [fmean(v) for v in slices])
    if n == nmax:
        return True, "full", point, 0.0
    if r > ceiling:
        return False, "variation", point, r
    if protect_zero and abs(point) <= r:
        return False, "sign", point, r
    return True, "early", point, r


def trial_teams(arr):
    design = RULES["trios"]
    n = len(arr)
    require(n == 286, "rotation")
    grouped = [float(sum(arr[i : i + 13], F()) / 13) for i in range(0, n, 13)]
    previous = None
    for k in design["check"]:
        prefix = grouped[: k // 13]
        point = fmean(prefix)
        r = radius(prefix, len(grouped), previous)
        if k == 286 or (
            k >= design["min"] and r <= design["target"] and abs(point) > r
        ):
            return k
        previous = point
    raise ValueError("no fallback")


def sign(x):
    return (x > 0) - (x < 0)


def flip(x, y):
    if sign(x) * sign(y) < 0:
        return "opposite"
    if x == y:
        return "same"
    if x == 0:
        return "missed"
    if y == 0:
        return "extra"
    return "magnitude"


def gate_pair(x, y):
    return "reverse" if x * y < 0 else "tied" if (x == 0) != (y == 0) else "same"
