"""What can be proved from a prefix? What if individual claims are rechecked instead?"""

import sys
from collections import Counter
from fractions import Fraction as F
from itertools import combinations
from pathlib import Path
from statistics import fmean

import budget_score as bc
import checkpoint as cp
from locked import DAYS
from play_budget import UNIT, B, N, data
from project import csv_bytes

from strength.adventure.chain_catalog import require
from strength.bands import band
from strength.contracts import TEAMS
from strength.scale import Calibration


def panel(path, extra=None):
    doc = data(path / "benchmark.json.xz")
    models = [
        bc.Model(
            i,
            key,
            {a: F(w) for a, w in arms.items()},
            {int(t): v for t, v in other.items()},
            tuple(tuple(z) for z in offset),
        )
        for i, key, arms, other, offset in doc["plans"]
    ]
    bank = bc.raw_index(doc["full"])
    if extra is not None:
        before = data(extra / "benchmark.json.xz")
        bank.update(
            {k: v for k, v in bc.raw_index(before["full"]).items() if k[0] == 99}
        )
    else:
        before = doc
    curves = {int(k): Calibration(**v) for k, v in before["curves"].items()}
    return models, curves, bank


def bound(series, bank, steps):
    # Exactly known comparison averages. The remaining subject draws are
    # each between no task credit and the full day. No new die distribution.
    m = series.model
    unit = UNIT * N
    values = []
    for l in series.grid:
        for j in range(20):
            fixed = sum(w * sum(bank[q, l, "base"][j]) for w, q in m.offset)
            start = sum(
                mass * sum(bank[m.code, l, arm][j][:steps])
                for arm, mass in m.shares.items()
            )
            values.append(F(100, unit) * (fixed + start))
    v = float(sum(values) / len(values))
    return series.choose(v), series.choose(v + 100 * (1 - steps * B / N))


def settled(series, bank):
    t = series.t
    # For a monotone fixed scale the endpoints suffice. Work backwards
    # to find the first guaranteed tick, then check the preceding tick.
    left = 0
    right = N // B
    while left < right:
        i = (left + right) // 2
        lo, hi = bound(series, bank, i)
        if band(t, lo) == band(t, hi):
            right = i
        else:
            left = i + 1
    lo, hi = bound(series, bank, right)
    full = series.sample(N)
    require(
        lo - 1e-8 <= full["score"] <= hi + 1e-8
        and band(t, lo) == band(t, hi) == full["grade"],
        "invalid early certificate",
    )
    if right:
        a, b = bound(series, bank, right - 1)
        require(band(t, a) != band(t, b), "not earliest")
    return right * B


def watch(series, n):
    flags = []
    x = series.daymeans(n)
    for j, (l, k) in enumerate(series.pairs[0]):
        c = n // B
        rows = [series.grid[l][k + b][:c] for b in range(2)]
        prior = fmean(v for r in rows for v in r[: c // 2])
        center = fmean(v for r in rows for v in r)
        width = cp.radius(
            [v for r in rows for v in r], 64, prior, [fmean(r) for r in rows]
        )
        require(abs(center - x[j]) < 2e-8, "different position")
        flags.append(n < N and abs(x[j]) <= width)
    return flags


def additional(actors, curves, bank, dest):
    study = bc.world(actors, curves, bank)
    adaptive = bc.selection(study, "repeat")
    rows = []
    details = []
    cmp = {}
    unsafe = 0
    for key, s in study.items():
        m = s.model
        n = adaptive[key]["n"]
        flags = watch(s, n)
        x, y = s.daymeans(n), s.daymeans(N)
        pairs = [b if flag else a for a, b, flag in zip(x, y, flags, strict=True)]
        before = adaptive[key]
        after = s.choose(fmean(pairs))
        exact = s.sample(N)
        cmp[key] = [exact["score"], after]
        require(
            abs(fmean(x) - before["net"]) < 2e-8
            and abs(fmean(y) - exact["net"]) < 2e-8,
            "unbalanced total",
        )
        extra = sum(flags) * len(m.shares) * 2 * (N - n)
        for j, (l, k) in enumerate(s.pairs[0]):
            if flags[j] or cp.sign(x[j]) != cp.sign(y[j]):
                details.append(
                    {
                        "identity": m.name,
                        "level": l,
                        "day": DAYS[(s.t - 1) * 5 + k // 4],
                        "party": TEAMS[(k // 2) % 2],
                        "n": n,
                        "mean": x[j],
                        "full": y[j],
                        "risk": flags[j],
                        "direction": cp.flip(x[j], y[j]),
                        "rankEligible": False,
                    }
                )
        rows.append(
            {
                "identity": m.name,
                "tier": s.t,
                "proven": settled(s, bank),
                "attempt": n,
                "dayChecks": sum(flags),
                "extra": extra,
                "residualOpposite": sum(a * b < 0 for a, b in zip(pairs, y)),
                "residualZeroChanges": sum(
                    (a == 0) != (b == 0) for a, b in zip(pairs, y)
                ),
                "gradeChanged": band(s.t, after) != exact["grade"],
                "maxPP": max(abs(a - b) for a, b in zip(pairs, y)),
                "rankEligible": False,
            }
        )
    for t in bc.LEVELS:
        unsafe += sum(
            (a - c) * (b - d) < 0
            for (a, b), (c, d) in combinations(
                [v for (i, k), v in cmp.items() if k == t], 2
            )
        )
    (dest / "bounds.csv").write_bytes(csv_bytes(rows))
    (dest / "day-risk.csv").write_bytes(csv_bytes(details))
    print(
        "certificates",
        Counter(r["proven"] for r in rows),
        "extra",
        sum(r["extra"] for r in rows),
        "flags",
        sum(r["dayChecks"] for r in rows),
        "misses",
        sum(r["residualOpposite"] for r in rows),
        "zero",
        sum(r["residualZeroChanges"] for r in rows),
        "grades",
        sum(r["gradeChanged"] for r in rows),
        "order",
        unsafe,
        flush=True,
    )
    return rows, details, unsafe


if __name__ == "__main__":
    root = Path(sys.argv[1])
    additional(*panel(root), root)
    additional(*panel(root / "validation", root), root / "validation")
