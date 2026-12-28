"""Portable checks for timed prefixes and full paired deliveries. Never run a timed job to read a report."""

import csv
import json
import sys
from itertools import combinations
from pathlib import Path
from statistics import fmean

import budget_score as sc
import certify
import play_budget as pb
import withheld
from project import csv_bytes

from strength.adventure.chain_catalog import require
from strength.storage import ROOT

PUBLIC = ROOT / "docs/work-notes/sampling-20261229"


def load(path):
    return json.loads(path.read_bytes())


def controls(root, previous=None, final=False):
    models, curves, bank = certify.panel(root, previous)
    require(len(models) == (13 if previous else 16), "incomplete panel")
    signed = pb.data(pb.FROZEN)
    book = pb.reference(signed)
    if previous:
        cohort = pb.data(pb.FROZEN.with_name("reference.json.xz"))
        earlier = {
            (v["key"], v["level"], arm): cells
            for stage in cohort["entries"].values()
            for v in stage
            for arm, w, code, cells in v["total"]
        }
        require(
            tuple(m.name for m in models) == withheld.identities(final), "test exposure"
        )
    else:
        require(tuple(m.name for m in models) == pb.SUBJECTS, "different panel")
    for (i, lv, arm), values in bank.items():
        key = pb.paired.PEOPLE[i] if i >= 97 else models[i].name
        if previous and i < 97:
            baseline = earlier[key, lv, arm]
            require(
                [tuple(row[:3]) for row in baseline] == pb.paired.coordinate(lv),
                "unmatched confirmation",
            )
            require(
                all(
                    abs(sum(v) / pb.UNIT / pb.N - ref[3]) < 1.0e-9
                    for v, ref in zip(values, baseline, strict=True)
                ),
                "held-out day changed",
            )
        else:
            source = book[key, lv, arm]["rows"]
            require(
                [sum(v) for v in values] == [v["sum"][2] for v in source],
                "signed day changed",
            )
    return models, curves, bank


def rates(models, curves, bank, source, target=None):
    items = sc.world(models, curves, bank)
    rows, summary, pairs = sc.compare(items, models, curves)
    for label, expected in [("study", summary), ("by-seat", rows), ("reversed", pairs)]:
        file = source / (label + ".csv")
        if expected:
            require(
                file.read_bytes() == csv_bytes(expected),
                "different result table: " + label,
            )
        else:
            require(not file.exists(), "stale exceptions")
    if target is not None:
        bounds, risk, reverse = certify.additional(models, curves, bank, target)
        for name in ["bounds.csv", "day-risk.csv"]:
            require(
                (source / name).read_bytes() == (target / name).read_bytes(),
                "different fallback",
            )
        return bounds, risk, reverse


def timings(source, models, curves, bank, files):
    results = []
    by = {m.name: m for m in models}
    for file in files:
        grants = load(source / file)
        for r in grants:
            require(
                not r["rankEligible"] and r["wall"] > 0 and 0 < r["setup"] < r["wall"],
                "invalid trial",
            )
            m = by[r["identity"]]
            selected = sc.world([m], curves, bank)
            method = r["policy"]
            expected = [
                selected[m.code, k].stop("repeat" if method == "risk" else method)["n"]
                for k in sc.LEVELS
            ]
            require(r["levels"] == expected, "timed trials used a different stop")
            use = {}
            if method == "risk":
                for t in sc.LEVELS:
                    v = selected[m.code, t]
                    for (l, j), flag in zip(
                        v.pairs[0], certify.watch(v, expected[t - 1]), strict=True
                    ):
                        if flag:
                            use.setdefault(str(l), []).extend((j, j + 1))
            require(r.get("promoted", {}) == use, "promotion changed")

            def count(l, j, use=use, expected=expected):
                return pb.N if j in use.get(str(l), ()) else expected[sc.tier(l) - 1]

            wanted = len(m.shares) * sum(
                count(l, j) for l in range(1, 21) for j in range(20)
            )
            require(
                wanted == r["draws"]
                and sum(s[2] for s in r["stages"]) <= r["wall"]
                and len(r["receipt"]) == 64,
                "partial replay",
            )
            results.append(
                {
                    "identity": m.name,
                    "execution": file.removesuffix(".json"),
                    "mode": method,
                    "confirm": wanted,
                    "levels": "/".join(map(str, r["levels"])),
                    "seconds": round(r["wall"], 4),
                    "setup": round(r["setup"], 4),
                    "workerSelection": round(sum(row[3] for row in r["stages"]), 4),
                    "workerConfirmation": round(sum(row[4] for row in r["stages"]), 4),
                    "rankEligible": False,
                }
            )
    require(
        len(results)
        == len({(r["identity"], r["execution"], r["mode"]) for r in results}),
        "duplicate timing",
    )
    return results


def figures(root, part):
    folder = root / part if part else root
    trio = controls(folder, root if part else None, part == "challenge")
    bank = trio[2]
    models, curves = trio[:2]
    path = folder / "bounds.csv"
    with path.open(encoding="utf-8-sig") as stream:
        risks = list(csv.DictReader(stream))
    queue = sc.world(models, curves, bank)
    study = sc.selection(queue, "repeat")
    full = sc.selection(queue, "exact")
    final = {}
    order = 0
    max_sign = 0
    zeros = 0
    for k, s in queue.items():
        n = study[k]["n"]
        flags = certify.watch(s, n)
        initial = s.daymeans(n)
        end = s.daymeans(pb.N)
        protected = [
            y if flag else x for x, y, flag in zip(initial, end, flags, strict=True)
        ]
        max_sign = max(
            [max_sign] + [abs(y) for x, y in zip(protected, end) if x * y < 0]
        )
        zeros += sum((x == 0) != (y == 0) for x, y in zip(protected, end))
        final[k] = s.choose(fmean(protected))
    for t in sc.LEVELS:
        order += sum(
            (final[i, t] - final[j, t]) * (full[i, t]["score"] - full[j, t]["score"])
            < 0
            for i, j in combinations([m.code for m in models], 2)
        )
    with (folder / "study.csv").open(encoding="utf-8-sig") as stream:
        summary = list(csv.DictReader(stream))
    count = {v["policy"]: int(v["confirm"]) for v in summary}
    return {
        "panel": part or "original",
        "roles": len(models),
        "full": count["exact"],
        "repeated": count["repeat"],
        "extra": sum(int(r["extra"]) for r in risks),
        "flags": sum(int(r["dayChecks"]) for r in risks),
        "opposite": sum(int(r["residualOpposite"]) for r in risks),
        "zeroChanges": zeros,
        "largestOppositePP": max_sign,
        "grades": sum(r["gradeChanged"] == "True" for r in risks),
        "order": order,
        "guaranteedOnlyAtEnd": sum(int(r["proven"]) == 2048 for r in risks),
        "rankEligible": False,
    }


def compile_tables(root):
    groups = ["", "validation", "challenge"]
    views = [figures(root, part) for part in groups]
    print(views, flush=True)
    (root / "protection.csv").write_bytes(csv_bytes(views))
    for folder, files in [
        (root, ["actual.json", "resident.json", "confirm.json", "reverse.json"]),
        (root / "challenge", ["confirm.json", "reverse.json"]),
    ]:
        stats = timings(
            folder,
            *controls(folder, root if folder != root else None, folder != root),
            files,
        )
        (folder / "elapsed.csv").write_bytes(csv_bytes(stats))


if __name__ == "__main__":
    compile_tables(Path(sys.argv[1]))
