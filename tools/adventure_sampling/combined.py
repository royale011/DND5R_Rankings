"""Do task-specific and ordering warnings catch different errors? A retrospective combination."""

import sys
from collections import Counter
from itertools import combinations
from pathlib import Path
from statistics import fmean

import budget_score as sc
import certify
import checkpoint as cp
from project import csv_bytes

from strength.adventure.chain_catalog import require
from strength.bands import band


def explore(models, curves, bank, out):
    items = sc.world(models, curves, bank)
    result = []
    diffs = []
    for option in ("repeat", "repeat-order"):
        preliminary = sc.selection(items, option)
        costs = Counter()
        completed = {}
        target = {}
        losses = []
        worst = 0
        failed = 0
        for pair, s in items.items():
            n = preliminary[pair]["n"]
            model = s.model
            x = s.daymeans(n)
            y = s.daymeans(sc.N)
            extra = certify.watch(s, n)
            final = [b if flag else a for a, b, flag in zip(x, y, extra, strict=True)]
            require(len(final) == len(sc.LEVELS[s.t]) * 10, "calendar counts")
            costs["full"] += sc.N * len(y) * len(model.shares) * 2
            costs["initial"] += n * len(y) * len(model.shares) * 2
            costs["extra"] += (sc.N - n) * sum(extra) * len(model.shares) * 2
            costs["changed"] += sum(extra)
            costs["zero"] += sum((a == 0) != (b == 0) for a, b in zip(final, y))
            costs["direction"] += sum(a * b < 0 for a, b in zip(final, y))
            costs["days"] += len(y)
            worst = max(worst, max(abs(a - b) for a, b in zip(final, y)))
            t = s.t
            completed[pair] = s.choose(fmean(final))
            target[pair] = s.sample(sc.N)["score"]
            losses.append(abs(completed[pair] - target[pair]))
            failed += int(band(t, completed[pair]) != band(t, target[pair]))
        orders = Counter()
        maxgap = 0.0
        for t in sc.LEVELS:
            for a, b in combinations(models, 2):
                left = a.code, t
                right = b.code, t
                x = completed[left] - completed[right]
                y = target[left] - target[right]
                tag = cp.gate_pair(x, y)
                orders[tag] += 1
                if tag != "same":
                    maxgap = max(maxgap, abs(y))
                    diffs.append(
                        {
                            "base": option,
                            "first": a.name,
                            "second": b.name,
                            "tier": t,
                            "approx": x,
                            "actual": y,
                            "status": tag,
                            "rankEligible": False,
                        }
                    )
        result.append(
            {
                "base": option,
                "nominal": costs["full"],
                "confirmed": costs["initial"] + costs["extra"],
                "extra": costs["extra"],
                "checks": costs["changed"],
                "totalDays": costs["days"],
                "sign": costs["direction"],
                "zero": costs["zero"],
                "maxPP": worst,
                "grade": failed,
                "order": orders["reverse"],
                "ties": orders["tied"],
                "largestOrderGap": maxgap,
                "meanError": fmean(losses),
                "maxError": max(losses),
                "rankEligible": False,
            }
        )
    (out / "combined.csv").write_bytes(csv_bytes(result))
    if diffs:
        (out / "combined-pairs.csv").write_bytes(csv_bytes(diffs))
    return result


if __name__ == "__main__":
    root = Path(sys.argv[1])
    for folder in [root, root / "validation", root / "challenge"]:
        for row in explore(
            *certify.panel(folder, None if folder == root else root), folder
        ):
            print(
                folder.name,
                row["base"],
                row["confirmed"],
                row["sign"],
                row["grade"],
                row["order"],
                round(row["maxPP"], 4),
            )
