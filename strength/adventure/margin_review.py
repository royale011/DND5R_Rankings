"""Historical and prospective matched comparisons. No decisions or rating writes."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from itertools import combinations

from . import marginal
from .field_profiles import require
from .validation import digest

# Costs and deaths are deliberately outside the task score.
LABELS = (
    "opposite-up",
    "opposite-down",
    "ref-only-up",
    "ref-only-down",
    "same",
    "flat-gap",
    "aligned",
    "open",
)


def sign(lo, hi):
    require(lo <= hi, "inverted change")
    return 1 if lo > 0 else -1 if hi < 0 else 0 if lo == hi else None


def classify(own, ref):
    """Use the entire interval, never a midpoint or rounded display value."""
    a = sign(*own)
    b = sign(*ref)
    delta = (own[0] - ref[1], own[1] - ref[0])
    net = sign(*delta)
    if a is None or net is None:
        return "open"
    if a == 0:
        return "same" if not net else "ref-only-up" if net > 0 else "ref-only-down"
    if net == 0:
        return "flat-gap"
    if net == a:
        return "aligned"
    require(a == b, "inconsistent reference")
    return "opposite-up" if a > 0 else "opposite-down"


@lru_cache(maxsize=1024)
def points(raw, unit=1):
    z = F(raw) * unit * 2
    require(z.denominator == 1 and 0 <= z <= 200, "expected exact half-points")
    return int(z)


def read(a, b=None, unit=1):
    lo = points(a, unit)
    hi = lo if b is None else points(b, unit)
    require(lo <= hi, "inverted observation")
    return lo, hi


def bounded(text):
    require(len(text) == 3 and set(text) <= {"Y", "-", "?"}, "bad objective bounds")
    return mask(text.replace("?", "-"))[0], mask(text.replace("?", "Y"))[0]


def mask(text):
    require(len(text) == 3 and set(text) <= {"Y", "-"}, "bad objective mask")
    score = sum(w for x, w in zip(text, (85, 85, 30), strict=True) if x == "Y")
    return score, score


@dataclass(frozen=True, order=True)
class Context:
    day: str
    subject: str
    measure: str
    grid: str
    panel: str
    environment: str


def label(items):
    return "|".join(f"{k}={v}" for k, v in items) or "-"


class Cells:
    def __init__(self):
        self.data = defaultdict(dict)
        self.excluded = Counter()
        self.goals = defaultdict(Counter)

    def add(self, ctx, arms, seed, own, ref, components=None):
        require(type(seed) is int and 0 <= seed < 2**32, "bad opening")
        require(arms and len(dict(arms)) == len(arms), "missing or duplicate factor")
        for lo, hi in (own, ref):
            require(
                type(lo) is int and type(hi) is int and 0 <= lo <= hi <= 200,
                "bad outcome",
            )
        group = self.data[ctx].setdefault(tuple(arms), {})
        require(seed not in group, "duplicated opening")
        if ctx.day == "4D":
            require(
                components is not None and len(components) == 2,
                "missing objective attribution",
            )
            for side, tag, score in zip(
                ("team", "ref"), components, (own, ref), strict=True
            ):
                require(bounded(tag) == score, "unearned objective credit")
                for goal, flag in zip(("Pillar", "Exit", "Body"), tag, strict=True):
                    self.goals[ctx, tuple(arms)][side + goal] += flag == "Y"
                    self.goals[ctx, tuple(arms)][side + goal + "Possible"] += (
                        flag != "-"
                    )
        group[seed] = (*own, *ref)


def fmt(total, n):
    v = F(total, 2 * n)
    return str(v.numerator) if v.denominator == 1 else str(v)


def compare(left, right):
    require(left and left.keys() == right.keys(), "unequal or empty openings")
    n = len(left)
    totals = [0] * 8
    examples = Counter()
    first = {}
    for seed, start in left.items():
        end = right[seed]
        require(len(start) == len(end) == 4, "wrong comparison shape")
        for i, x in enumerate((*start, *end)):
            totals[i] += x
        own = (end[0] - start[1], end[1] - start[0])
        ref = (end[2] - start[3], end[3] - start[2])
        for k, l, h in (
            ("team", *own),
            ("ref", *ref),
            ("net", own[0] - ref[1], own[1] - ref[0]),
        ):
            direction = sign(l, h)
            if direction in (1, -1):
                key = k + ("Up" if direction == 1 else "Down")
                examples[key] += 1
                first.setdefault(key, seed)
    a, b, c, d, e, f, g, h = totals
    team = (e - b, f - a)
    base = (g - d, h - c)
    direction = classify(team, base)
    change = (team[0] - base[1], team[1] - base[0])
    if direction.startswith("opposite"):
        # Cross-check the reversal against the separate paired probability implementation.
        report = marginal.partition(
            *[
                [(seed, F(z[i], 200), F(z[i + 1], 200)) for seed, z in rows.items()]
                for rows in (left, right)
                for i in (0, 2)
            ]
        )
        for tag, bounds in [("own", team), ("ref", base), ("change", change)]:
            require(
                all(
                    report[tag][v] * 200 * n == num
                    for v, num in zip(("low", "high"), bounds, strict=True)
                ),
                "paired probability mismatch",
            )
    fields = {
        k + suffix: fmt(number, n)
        for k, values in [
            ("teamBefore", (a, b)),
            ("refBefore", (c, d)),
            ("netBefore", (a - d, b - c)),
            ("teamAfter", (e, f)),
            ("refAfter", (g, h)),
            ("netAfter", (e - h, f - g)),
            ("teamChange", team),
            ("refChange", base),
            ("netChange", change),
        ]
        for suffix, number in zip(("Low", "High"), values, strict=True)
    }
    keys = ("teamUp", "teamDown", "refUp", "refDown", "netUp", "netDown")
    return {
        "n": n,
        "direction": direction,
        **fields,
        **{k: examples[k] for k in keys},
        **{"first" + k[0].upper() + k[1:]: first.get(k, "") for k in keys},
    }


def comparisons(source, cells):
    """Order is from an explicitly registered baseline, then lexical, never by score."""
    for ctx, arms in sorted(cells.data.items()):
        panel = {k: digest(sorted(v)) for k, v in arms.items()}
        for x, y in combinations(sorted(arms), 2):
            require([k for k, _ in x] == [k for k, _ in y], "inconsistent axes")
            changed = [i for i, (u, v) in enumerate(zip(x, y, strict=True)) if u != v]
            if len(changed) != 1:
                continue
            i = changed[0]
            axis = x[i][0]
            if panel[x] != panel[y]:
                cells.excluded["unmatched-opening-sets"] += 1
                continue
            start, finish = x, y
            if y[i][1] in BASELINES.get(axis, ()) and x[i][1] not in BASELINES.get(
                axis, ()
            ):
                start, finish = y, x
            sizes = compare(arms[start], arms[finish])
            contributions = {
                k: ""
                for k in (
                    "teamPillar",
                    "teamExit",
                    "teamBody",
                    "refPillar",
                    "refExit",
                    "refBody",
                )
            }
            if ctx.day == "4D":
                intervals = {}
                for k in contributions:
                    current = cells.goals[ctx, finish]
                    prior = cells.goals[ctx, start]
                    lo = current[k] - prior[k + "Possible"]
                    hi = current[k + "Possible"] - prior[k]
                    intervals[k] = (lo, hi)
                    contributions[k] = lo if lo == hi else f"{lo}..{hi}"
                for side in ("team", "ref"):
                    for index, suffix in enumerate(("Low", "High")):
                        value = sum(
                            weight * intervals[side + name][index]
                            for name, weight in [
                                ("Pillar", 85),
                                ("Exit", 85),
                                ("Body", 30),
                            ]
                        )
                        require(
                            fmt(value, sizes["n"]) == sizes[side + "Change" + suffix],
                            "attribution failure",
                        )
            yield {
                "source": source,
                **vars(ctx),
                "fixed": label(start[:i] + start[i + 1 :]),
                "axis": axis,
                "before": start[i][1],
                "after": finish[i][1],
                "seedSet": panel[x],
                **sizes,
                **contributions,
            }


BASELINES = {
    "start": ("now",),
    "timer": ("first",),
    "payer": ("warlock",),
    "guards": ("block",),
    "web": ("bow",),
    "cover": ("none",),
    "warning": ("quiet",),
    "attempts": ("usual",),
    "identification": ("portrait",),
    "exitMode": ("old",),
    "action": ("direct", "hunch"),
    "plan": ("respond", "base", "quiet", "plain"),
    "opening": ("late",),
    "order": ("mass", "usual", "through", "same", "stay", "regular", "respond"),
    "information": ("hit", "name"),
    "policy": ("regular", "rest", "usual", "standard", "plain", "follow"),
    "gear": ("travel",),
    "cost": ("normal", "hit", "name"),
    "style": ("standard", "guard", "regular"),
    "layout": ("near",),
    "target": ("first",),
    "inclination": ("regular",),
    "protocol": (
        "regular",
        "fixed",
        "plain",
        "ordinary",
        "name",
        "first",
        "standard",
        "usual",
        "base",
        "follow",
        "clear-stay-6",
        "center",
        "search",
        "silent",
    ),
    "seatOrder": ("usual",),
    "AC": ("13",),
    "version": ("relay", "corrected"),
    "enemy": ("reserve",),
    "waitRounds": ("0",),
    "activation": ("room",),
    "preparation": ("rest",),
    "brief": ("earned",),
    "focus": ("without",),
    "variant": (
        "usual",
        "ordinary",
    ),
    "appearance": ("compare",),
    "care": ("mass",),
    "duty": ("fixed",),
}
