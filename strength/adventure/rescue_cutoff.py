"""Sensitivity of the first emergency window. Do not turn an unsupported forecast into a failure."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

from strength.adventure import road_safety as gate
from strength.adventure import unreached_station as late
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import steed_account as horse
else:
    import steed_account as horse

PUBLIC = ROOT / "docs/work-notes/road-window-20261225"
SCOPES = ("all", "laterExcluded", "retainSteeds", "noActions", "noActionsOrReturns")


def listings(x):
    # Each upper bound is a stress test. Even if a personal outcome is
    # considered closed here, no civilians have been pronounced dead.
    return {
        "all": x["high"],
        "laterExcluded": x["low"] + x["unknown"],
        "retainSteeds": x["low"] + x["unknown"] - x["still"] + x["mount"],
        "noActions": x["low"] + x["unknown"] - x["still"],
        "noActionsOrReturns": x["low"],
    }


def measurements(stable):
    table = defaultdict(Counter)
    with (
        lzma.open(stable / horse.TAPE) as reserve,
        lzma.open(gate.PUBLIC / gate.TAPE) as original,
    ):
        for j, case in enumerate(gate.engine.replay.model.fresh()):
            who, more = json.loads(next(reserve))
            seed, items = json.loads(next(original))
            require(who == seed == case[0], "other evidence")
            mounted = {(x[0], x[2]) for x in more}
            for i, _h, g, a, s, *trace in items:
                if a != "respond":
                    continue
                record = gate.admit("cutoff", s, trace, False)
                _, (end, after), _, _ = trace
                stopped = end == "incapacitated"
                require(
                    not record["unknown"] or stopped or record["transfer"],
                    "other route",
                )
                if stopped:
                    require(
                        not after[1] and not after[4] and after[8], "revisit episode"
                    )
                for batch in ("all", "ab"[j // 286]):
                    t = table[g, batch, i]
                    t.update(
                        n=1,
                        unknown=record["unknown"],
                        still=int(stopped) * record["unknown"],
                        mount=int(stopped and (i, g) in mounted) * record["unknown"],
                    )
        require(not reserve.read(1) and not original.read(1), "missing opening")
    subjects = []
    for line in data(late.PUBLIC / "status.csv"):
        if line["arm"] != "respond":
            continue
        grid, batch, i = line["grid"], line["batch"], int(line["index"])
        t = table[grid, batch, i]
        t["low"] = int(line["earned"])
        t["high"] = int(line["original"])
        require(
            t["n"] == (572 if batch == "all" else 286)
            and t["high"] == t["low"] + t["unknown"] + 9 * (t["n"] - int(line["done"])),
            "lost terminal receipt",
        )
        subjects.append(
            dict(
                grid=grid, batch=batch, index=i, **t, **listings(t), rankEligible=False
            )
        )
    rows = []
    keys = list(combinations(range(1, 41), 2))
    joint = {}
    for grid in gate.GRIDS:
        for batch in ("a", "b", "all"):
            books = {
                a["index"]: a
                for a in subjects
                if a["grid"] == grid and a["batch"] == batch
            }
            for arm in SCOPES:
                out = set()
                for a, b in keys:
                    if books[a]["low"] > books[b][arm]:
                        out.add((a, b))
                    if books[b]["low"] > books[a][arm]:
                        out.add((b, a))
                joint[grid, batch, arm] = out
                leads = sum(books[i]["low"] > books[0][arm] for i in range(1, 41))
                behind = sum(books[i][arm] < books[0]["low"] for i in range(1, 41))
                rows.append(
                    {
                        "grid": grid,
                        "batch": batch,
                        "arm": arm,
                        "ahead": leads,
                        "behind": behind,
                        "ordered": len(out),
                        "pairs": len(keys),
                        "rankEligible": False,
                    }
                )
    four = []
    for arm in SCOPES:
        robust = set.intersection(
            *(joint[g, b, arm] for g in gate.GRIDS for b in ("a", "b"))
        )
        four.append(
            {
                "arm": arm,
                "sameFour": len(robust),
                "identities": digest(sorted(robust)),
                "rankEligible": False,
            }
        )
    return {"subjects": subjects, "comparison": rows, "both": four}


def meta(stable):
    return {
        "schema": "scope-alternatives-1",
        "rankEligible": False,
        "arms": list(SCOPES),
        "source": [
            sha((s / "evidence.json").read_bytes())
            for s in (stable, late.PUBLIC, gate.PUBLIC)
        ],
        "program": sha(Path(__file__).read_bytes()),
    }


def write(folder, stable):
    require(
        not folder.exists() and not folder.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    folder.mkdir()
    tables = measurements(stable)
    report = meta(stable)
    report["files"] = [save(folder, name, rows) for name, rows in tables.items()]
    (folder / "evidence.json").write_bytes(encode(report) + b"\n")


def verify(folder=PUBLIC, stable=horse.PUBLIC):
    report = json.loads((folder / "evidence.json").read_bytes())
    files = report.pop("files")
    require(report == meta(stable), "changed policy")
    output = measurements(stable)
    for (k, t), (f, n, crc) in zip(output.items(), files, strict=True):
        require(
            f.split(".")[0] == k
            and n == len(t)
            and sha((folder / f).read_bytes()) == crc
            and data(folder / f) == [{k: str(v) for k, v in x.items()} for x in t],
            "changed " + k,
        )
    return len(output["subjects"])


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 3:
        write(args[0], args[1])
    else:
        print(verify(*args))
