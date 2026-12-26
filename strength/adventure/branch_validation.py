"""Independent of the 64-opening pilot, but still a development comparison.

The choice was made after profiling. Do not tune it on these new suffixes
or present their costs as those of a working checkpoint implementation.
"""

import sys
from collections import Counter
from fractions import Fraction as F
from math import sqrt
from pathlib import Path
from statistics import variance

from . import branch_evidence as evidence
from . import branch_precision as precision
from . import branch_replay as replays
from . import branch_roads as roads
from . import branch_tables as tables
from .chain_catalog import require
from .margin_review import LABELS, classify
from .ritual_trials import load, record
from .validation import digest

RULE = {
    "level": 2,
    "node": "den",
    "count": 2,
    "grid": roads.GRIDS,
    "start": roads.DEVELOP,
    "stop": roads.END,
}


def blocks(home, root):
    for k, rows in replays.streams(home, root, RULE["start"], RULE["stop"]):
        sub = [
            x
            for x in rows
            if x["q"]["level"] == RULE["level"] and replays.hit(x, RULE["node"])
        ]
        if sub:
            yield k, sub


def run(home, root, n):
    require(1 <= n <= 16, "worker limits")
    folder = root / "validation"
    codes = replays.bind(home, folder)
    require(codes == load(root / "pilot", "links"), "different engine")
    if not (folder / "planned.gz").exists():
        record(folder, "planned", RULE)
    require(digest(load(folder, "planned")) == digest(RULE), "new policy")
    for k, group in blocks(home, root):
        qs = replays.requests(group, RULE["node"], RULE["count"])
        replays.launch(folder, "den-" + k, codes[k], qs, n)


def verify(home, work, meta):
    root = work / "validation"
    codes = replays.bind(home, root)
    require(
        codes == meta["programs"] and digest(load(root, "planned")) == digest(RULE),
        "different validation arm",
    )
    meta["followup"] = RULE
    for k, rows in blocks(home, work):
        yield from evidence.audit_arm(
            k,
            RULE["node"],
            rows,
            root,
            codes,
            meta,
            copies=RULE["count"],
            section="confirm",
        )


def evaluate(base, children, cost):
    seeds = roads.seeds(RULE["start"], RULE["stop"])
    roots = [
        x for x in base if int(x["level"]) == RULE["level"] and int(x["seed"]) in seeds
    ]
    cells = tables.index(roots + children)
    tables.validate(cells, set(seeds), ("den",), 2)
    result = []
    for grid in RULE["grid"]:
        price = next(
            F(r["mean"])
            for r in cost
            if int(r["level"]) == 2
            and r["grid"] == grid
            and r["site"] == "den"
            and int(r["copies"]) == 2
            and r["group"] == "pilot"
        )
        for label, ids in (
            ("all", seeds),
            ("A", seeds[0::4] + seeds[1::4]),
            ("B", seeds[2::4] + seeds[3::4]),
        ):
            n = len(ids)
            require(n == (448 if label == "all" else 224), "wrong confirmation sample")
            before = tables.readings(cells, ids, 2, grid)
            after = tables.readings(cells, ids, 2, grid, "den", 2)
            shifts = {
                s + "_" + item: F(0)
                for s in roads.SIDES
                for item in ("cargo", "hostage", "village", "deaths")
            }
            ratios = []
            first = extra = single = both = 0
            for j, k in enumerate(ids):
                sides = [(s, 2, k, grid) for s in roads.SIDES]
                v = []
                for index in (0, 1):
                    a, b = [
                        tables.projection(cells, key, "den", index) for key in sides
                    ]
                    v.append((a[0] - b[0]) * 100)
                require(
                    sum(v) / 2 == 100 * after[j].confirmed
                    and v[0] == 100 * before[j].confirmed,
                    "wrong conditional weight",
                )
                ratios.append(v)
                for q in sides:
                    original = cells[q, "day", 0]
                    for face, second in cells.get((q, "den", 1), {}).items():
                        prior = original[face]
                        for item in ("cargo", "hostage", "village", "deaths"):

                            def outcome(x, item=item):
                                if item in ("cargo", "hostage"):
                                    return int(x[item])
                                return x["life"].count(
                                    "V" if item == "village" else "D"
                                )

                            shifts[q[0] + "_" + item] += F(
                                outcome(second) - outcome(prior), 2 * len(original)
                            )
                first += a[2] + b[2]
                extra += a[1] + b[1]
                single += bool(a[1]) != bool(b[1])
                both += bool(a[1]) and bool(b[1])
            between, within = precision.components(ratios)
            fixed = max(F(0), between)
            fraction = (fixed + within / 2) / (fixed + within)
            a, b = [
                100
                * tables.avg(
                    [
                        getattr(p, side)[0] - getattr(q, side)[0]
                        for p, q in zip(after, before, strict=True)
                    ]
                )
                for side in ("own", "ref")
            ]
            for side, delta in (("full", a), ("ref", b)):
                require(
                    75 * shifts[side + "_cargo"] + 25 * shifts[side + "_hostage"]
                    == n * delta,
                    "unreconciled task delta",
                )
            empirical = variance([p.confirmed for p in after]) / variance(
                [p.confirmed for p in before]
            )
            result.append(
                {
                    "level": 2,
                    "grid": grid,
                    "group": label,
                    "single": single,
                    "both": both,
                    "before": 100 * tables.avg([p.confirmed for p in before]),
                    "beforeSE": sqrt(
                        float(variance([100 * p.confirmed for p in before])) / n
                    ),
                    "base": first,
                    "calls": first + extra,
                    "own": a,
                    "ref": b,
                    "net": a - b,
                    "direction": classify((a, a), (b, b)),
                    "within": within,
                    "between": fixed,
                    "model": fraction,
                    "actual": empirical,
                    "limitRatio": within / (2 * fixed + within),
                    "cost": F(extra, first),
                    "current": (1 + F(extra, first)) * fraction,
                    "meter": price,
                    "ideal": (1 + price) * fraction,
                    **shifts,
                    **precision.check(after),
                }
            )
    return result


def append_history(archive, followup):
    counts = Counter(r["direction"] for r in followup if r["group"] != "all")
    return archive + [
        {
            "scope": "nested-1A-confirm",
            "n": sum(counts.values()),
            **{k: counts[k] for k in LABELS},
        }
    ]


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
