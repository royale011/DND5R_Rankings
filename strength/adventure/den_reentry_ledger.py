"""Proof for one execution per arm, retrying only future dice, never the original road."""

import gzip
import json
import sys
from pathlib import Path

from strength.adventure import grid_policy as grids
from strength.adventure import junction_revisit, mouth_report
from strength.adventure.chain_catalog import require
from strength.adventure.ritual_trials import record
from strength.adventure.validation import digest

from . import den_reentry_proof as proof
from . import den_reentry_runs as runs
from . import den_reentry_short as short


def inspect(home, root, partial=False, small=False):
    mouth_report.verified()
    junction_revisit.verified()
    programs = {}
    cases = []
    records = []
    timelines = []
    batches = {g: {} for g in grids.MODES}
    geometry = {"primary": "square", "quarantined": {}}
    stamps = set()
    inputs = short.teams(home, root) if small else runs.packages(home, root, "all")
    for v, base, folder, path in inputs:
        if partial and not path.exists():
            continue
        if folder.name not in programs:
            info = json.loads((folder / "adventure/ambush-binding.json").read_bytes())
            programs[folder.name] = {
                s: set(map(tuple, m)) for s, m in info["floor"].items()
            }
        tiles = programs[folder.name]
        raw = json.loads(gzip.decompress(path.read_bytes()))
        plans = short.plans() if small else runs.roster(v["mode"])
        require(raw.keys() == plans.keys(), "missing variant")
        proof.matched(raw)
        first = None
        for name, plan in plans.items():
            item = raw[name]
            arm = name.split("-")[0]
            row, start, log = proof.summary(v, base, item, plan, arm)
            if first is None:
                first = digest(start)
            require(first == digest(start), "activation changed")
            index = (v["leaf"], v["mode"], name)
            require(index not in stamps, "duplicate visit")
            stamps.add(index)
            key = (v["seed"], v["level"], v["side"], v["face"], v["mode"], name)
            # Validate each geometry immediately. Retain any conflict
            # until both rulers have finished all of their cases.
            fault = ""
            try:
                proof.physical(v["grid"], key, (v, item, log, tiles))
            except grids.RangeConflict as error:
                fault = str(error)
            require(key not in batches[v["grid"]], "repeated geometry case")
            batches[v["grid"]][key] = fault
            records.append(row)
            if plan["repeat"] == 1 or v["mode"] == "listen" and arm == "confirm":
                timelines.append(
                    {
                        "leaf": v["leaf"],
                        "mode": v["mode"],
                        "trial": arm,
                        "copy": plan["repeat"],
                        "events": json.dumps(
                            proof.snapshot(base, item, start, log),
                            ensure_ascii=False,
                            separators=(",", ":"),
                            sort_keys=True,
                        ),
                    }
                )
        cases.append(
            {
                k: v[k]
                for k in (
                    "group",
                    "leaf",
                    "mode",
                    "level",
                    "side",
                    "seed",
                    "grid",
                    "face",
                    "ready",
                    "signed",
                    "life",
                    "past",
                    "archive",
                )
            }
            | {"activation": first, "program": folder.name, "count": len(raw)}
        )
        if len(cases) % 64 == 0:
            print(len(cases), len(records), flush=True)
    keys = sorted(set().union(*(d.keys() for d in batches.values())))
    if keys:
        geometry = grids.choose(
            {g: {k: rows.get(k, "") for k in keys} for g, rows in batches.items()},
            lambda g, k, msg: grids.consistent(not msg, msg),
        )
    if not partial:
        if small:
            require(
                len(cases) == 18 and len(records) == 720, "missing three-person control"
            )
        else:
            require(
                len(cases) == 556
                and len(records) == 4706
                and len({v["leaf"] for v in cases}) == 85,
                "missed starting state",
            )
    return {
        "cases": cases,
        "records": records,
        "timeline": timelines,
        "geometry": geometry,
    }


if __name__ == "__main__":
    home, root = map(Path, sys.argv[1:3])
    partial = "partial" in sys.argv
    data = inspect(home, root, partial, "small" in sys.argv)
    print(len(data["cases"]), len(data["records"]), data["geometry"], flush=True)
    if not partial:
        record(root, "checked", data)
