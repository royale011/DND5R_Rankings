"""End-to-end timed and matched progressive runs in the T13 rescue scenario."""

import json
import sys
import time
from fractions import Fraction as F
from itertools import combinations, product
from pathlib import Path
from statistics import fmean

import checkpoint as cp
import rescue as r
from project import csv_bytes

from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode

RULE = cp.RULES["rescue"]
SEED = RULE["holdout"]


def prefix(items, seed, ix, mode, upto):
    obs = [[], []]
    for j in range(upto):
        for wave, (a, b) in enumerate(
            zip(items[ix, j, mode], items[r.REF, j, mode], strict=True)
        ):
            require(a[0] == b[0], "same starts only")
            obs[wave].append(100 * (F(a[1]) - F(b[1])))
    return obs


def live(items, ix, upto):
    facts = []
    for m in r.MODES:
        samples = prefix(items, SEED, ix, m, upto)
        before = fmean(v for row in samples for v in row[: upto // 2])
        facts.append(
            cp.decision(samples, nmax=32, ceiling=RULE["target"], prior=before)
        )
    return all(v[0] for v in facts) and (
        upto == 16 or cp.sign(facts[0][2]) == cp.sign(facts[1][2])
    )


def schedule(root, where, kind):
    require(kind in ("exact", "growing", "quarter"), "policy")
    start = time.perf_counter()
    args = r.setup(root, where)
    ready = time.perf_counter()
    active = set(r.PEOPLE)
    results = {}
    stops = {}
    previous = 0
    times = []
    for number in {"exact": [16], "quarter": [4], "growing": [2, 4, 8, 16]}[kind]:
        if not active:
            break
        t = time.perf_counter()
        jobs = list(product(sorted(active | {r.REF}), range(previous, number), r.MODES))
        work = r.dispatch(args, where, jobs, SEED)
        for q in jobs:
            require(q not in results, "repeated prefix")
            results[q] = r.read(where, *q)
        for i in sorted(active):
            if kind != "growing" or live(results, i, number):
                stops[i] = number
                active.remove(i)
        previous = number
        times.append([number, len(jobs), len(active), time.perf_counter() - t, work])
        print(kind, number, len(active), round(times[-1][-2], 2), flush=True)
    require(not active and set(stops) == set(r.PEOPLE), "no final result")
    payload = [[i, j, m, q] for (i, j, m), q in sorted(results.items())]
    (where / "result.json").write_bytes(encode(payload))
    require(
        json.loads((where / "result.json").read_bytes()) == payload, "unstable output"
    )
    end = time.perf_counter()
    # Compare against the independent published bank only after all stop decisions.
    r.verify(where, SEED, results)
    book = json.loads((root / "people/party.json").read_bytes())
    paths = sum(2 * 286 * len(book["rows"][i][3]) for i, j, m in results)
    report = {
        "kind": kind,
        "setup": ready - start,
        "elapsed": end - start,
        "withComparison": time.perf_counter() - start,
        "paths": paths,
        "stops": stops,
        "steps": times,
        "rankEligible": False,
    }
    (where / "timing.json").write_bytes(encode(report))
    print(kind, "timed", paths, round(end - start, 3), flush=True)


def restore(seed):
    values = r.handles(None)
    return {
        (i, j, m): [
            [values[seed, i, m, b, j][col] for col in ("matched", "declared")]
            for b in (1, 2)
        ]
        for i, j, m in product(r.ID, range(16), r.MODES)
    }


def analyze(root, out):
    labels = r.handles(None)
    summary = []
    allrows = []
    times = {
        k: json.loads((root / k / "timing.json").read_bytes())
        for k in ("exact", "quarter", "growing")
    }
    for seed in RULE["series"]:
        items = restore(seed)
        stops = {
            i: next(n for n in [2, 4, 8, 16] if live(items, i, n)) for i in r.PEOPLE
        }
        if seed == SEED:
            require(
                {str(i): n for i, n in stops.items()} == times["growing"]["stops"],
                "noncausal stop",
            )
        for mode, style in product(r.MODES, ["quarter", "growing", "exact"]):
            pairs = {}
            for i in r.PEOPLE:
                n = {"quarter": 4, "growing": stops[i], "exact": 16}[style]

                def mean_at(k, idx=i, kind=mode, items=items, seed=seed):
                    q = prefix(items, seed, idx, kind, k)
                    return sum(sum(row) for row in q) / (2 * k)

                x, y = mean_at(n), mean_at(16)
                pairs[i] = (x, y, n)
                allrows.append(
                    {
                        "series": seed,
                        "mode": mode,
                        "plan": style,
                        "identity": labels[seed, i, mode, 1, 0]["identity"],
                        "waves": 2 * n,
                        "estimate": str(x),
                        "full": str(y),
                        "direction": cp.flip(x, y),
                        "rankEligible": False,
                    }
                )
            summary.append(
                {
                    "series": seed,
                    "mode": mode,
                    "plan": style,
                    "completed": sum(n == 16 for x, y, n in pairs.values()),
                    "worstPP": max(abs(float(x - y)) for x, y, n in pairs.values()),
                    "opposite": sum(x * y < 0 for x, y, n in pairs.values()),
                    "maxOppositePP": max(
                        [abs(float(y)) for x, y, n in pairs.values() if x * y < 0]
                        or [0]
                    ),
                    "reversedPairs": sum(
                        (a - c) * (b - d) < 0
                        for (a, b, _), (c, d, _) in combinations(pairs.values(), 2)
                    ),
                    "rankEligible": False,
                }
            )
    (out / "rescue.csv").write_bytes(csv_bytes(allrows))
    (out / "holds.json").write_bytes(
        encode({"measured": times, "summary": summary, "rankEligible": False})
    )


if __name__ == "__main__":
    root, out = map(Path, sys.argv[1:3])
    for method in sys.argv[3:]:
        schedule(root, root / method, method)
    analyze(root, out)
    print("closed")
