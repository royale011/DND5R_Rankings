"""Bind first approaches to the entire denominator. Keep the later diagnostic separate."""

import gzip
import json
import sys
from pathlib import Path

from strength.adventure import grid_policy
from strength.adventure.chain_catalog import require
from strength.adventure.ritual_trials import record
from strength.adventure.validation import digest

from . import care_request_first as initial
from . import care_request_proof as proof
from . import care_request_runs as repeat


def stages(source, seed, previous, work, which):
    if which == "first":
        for v, folder, reason, x, d in initial.inputs(source, work):
            yield v, folder, reason, x, x, d, "initial", initial.alternatives()
    else:
        for a in (repeat.tasks, repeat.remainder):
            for v, folder, tag, x, prior, d in a(seed, previous, work):
                plans = (
                    repeat.POLICIES
                    if a == repeat.tasks
                    else {"hostile": repeat.POLICIES["hostile"]}
                )
                yield (
                    v,
                    folder,
                    "missing" if a == repeat.tasks else "unchanged",
                    x,
                    prior,
                    d,
                    tag,
                    plans,
                )


def inspect(source, seed, previous, work, which, partial=False):
    previousMap = proof.precedent()
    rollset = {m: {} for m in grid_policy.MODES}
    rows = []
    logs = []
    cases = []
    programs = {}
    for v, folder, reason, old, before, d, tag, plans in stages(
        source, seed, previous, work, which
    ):
        if partial and not d.exists():
            continue
        if folder.name not in programs:
            doc = json.loads((folder / "adventure/ambush-binding.json").read_bytes())
            programs[folder.name] = {
                a: set(map(tuple, b)) for a, b in doc["floor"].items()
            }
        payload = json.loads(gzip.decompress(d.read_bytes()))
        require(payload.keys() == plans.keys(), "missing arm")
        stamps = []
        for label, plan in plans.items():
            x = payload[label]
            try:
                row, log = proof.verify(v, old, x, plan, label, tag, before)
                if label == "same":
                    ref = previousMap[row["leaf"]]
                    require(
                        all(
                            str(row[k]) == str(ref[k])
                            for k in (
                                "life",
                                "cargo",
                                "hostage",
                                "openCargo",
                                "openHostage",
                            )
                        ),
                        "changed control",
                    )
                if reason == "unchanged":
                    require(
                        not row["ask"]
                        and all(
                            before[k] == x[k] for k in before if k not in ("trace", "q")
                        ),
                        "unrelated party changed",
                    )
                elif row["meeting"]:
                    require(row["query"] == "care", "private object named")
            except Exception as exc:
                raise ValueError(
                    str([v["seed"], v["grid"], label, tag, d.name]) + " " + str(exc)
                ) from exc
            row["reason"] = reason
            k = (v["seed"], v["level"], v["side"], v["face"], tag, label)
            ruler = v["grid"]
            require(k not in rollset[ruler], "duplicate replay")
            trouble = ""
            try:
                proof.geometry(
                    ruler, k, (x, programs[folder.name], which != "first", log)
                )
            except grid_policy.RangeConflict as exc:
                trouble = str(exc)
            rollset[ruler][k] = trouble
            stamps.append(row["stamp"])
            rows.append(row)
            if label != "same" and reason != "unchanged":
                logs.append(
                    {key: row[key] for key in ("leaf", "visit", "copy", "trial")}
                    | {
                        "events": json.dumps(
                            proof.ledger(x, log),
                            sort_keys=True,
                            ensure_ascii=False,
                            separators=(",", ":"),
                        )
                    }
                )
        cases.append(
            {
                k: row[k]
                for k in (
                    "leaf",
                    "visit",
                    "copy",
                    "level",
                    "seed",
                    "grid",
                    "side",
                    "face",
                    "reason",
                )
            }
            | {
                "program": folder.name,
                "count": len(plans),
                "parent": digest(old),
                "comparison": digest(before),
                "stamp": digest(stamps),
            }
        )
        if len(cases) % 128 == 0:
            print(which, len(cases), len(rows), flush=True)
    keys = sorted(set().union(*(d.keys() for d in rollset.values())))
    grid = grid_policy.choose(
        {g: {k: z.get(k, "") for k in keys} for g, z in rollset.items()},
        lambda g, k, v: grid_policy.consistent(not v, v),
    )
    if not partial:
        require(
            (len(cases), len(rows))
            == ((868, 6076) if which == "first" else (288, 992)),
            "missing case",
        )
    return {"grid": grid, "cases": cases, "records": rows, "logs": logs}


if __name__ == "__main__":
    source, seed, previous, work = map(Path, sys.argv[1:5])
    partial = "partial" in sys.argv
    data = inspect(source, seed, previous, work, sys.argv[5], partial)
    if not partial:
        record(work, "checked", data)
    print(data["grid"], len(data["cases"]), len(data["records"]), len(data["logs"]))
