"""Regenerate calendar inputs without reusing the (potentially resumed) output packets."""

from __future__ import annotations

import argparse
import gzip
import json
import multiprocessing
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import companion_days as days
from .field_profiles import physical_set, require
from .live_pilot import HERE, ROOT, encode, sha, write

BOTH = {"mixed", "bard"}


def validate_coordinates(jobs, level):
    first = 5 * (days.cold.tier(level) - 1)
    keys = set()
    choices = set()
    for j in jobs:
        pair = (j["seed"], j["train"])
        require(pair in {(870251, 290117), (1208749, 290117), (431887, 913991)}, "unrecognized paired seeds")
        rep = int(pair[0] != 870251)
        if rep:
            choices.add(pair)
        key = (j["task"], j["team"], rep)
        require(
            key not in keys
            and j["days"] == [j["task"]]
            and j["kind"] == "day"
            and j["seats"] == ["candidate", "reference"]
            and j["policies"] == [0, 1, 2, 3],
            "missing participant or repeated task",
        )
        keys.add(key)
    require(
        keys == {(k, t, r) for k in range(first, first + 5) for t in BOTH for r in (0, 1)}
        and len(choices) == 1,
        "calendar is not the five paired tasks for this level",
    )
    return next(iter(choices))


def qualify(task, cards, options):
    root, spec = days.inputs(days.CTX, *task, cards / str(task[-1]) / "named", *options)
    require(
        (spec["samples"], spec["screen"]) == options
        and spec["region"] == "standard"
        and spec["level"] == task[-1],
        "incorrect run budget or world",
    )
    seeds = validate_coordinates(spec["jobs"], task[-1])
    return dict(
        case=task,
        source=sha(days.packed(spec).encode()),
        parent=root.name,
        engine=days.variant(root).name,
        second=seeds,
    )


def prepare(index, cards, work, output, workers):
    plan = json.loads((work / "plan.json").read_bytes())
    require(
        plan["model"] == sha(Path(days.__file__).read_bytes())
        and plan["companion"] == sha((HERE / days.SKILLS).read_bytes()),
        "changed calendar producer",
    )
    cpus = physical_set(workers)
    expected = days.roster(index, cards, list(dict.fromkeys(row[2] for row in plan["cases"])), None)
    require([list(q) for q in expected] == plan["cases"], "mismatched roster")
    require(
        not output.is_relative_to(ROOT) and not output.exists(), "new external verifier directory required"
    )
    output.mkdir(parents=True)
    with ProcessPoolExecutor(
        workers,
        mp_context=multiprocessing.get_context("spawn"),
        initializer=days.worker,
        initargs=(output, cpus),
    ) as pool:
        pending = [
            pool.submit(qualify, t, cards, (plan["samples"], plan["screen"])) for t in reversed(expected)
        ]
        items = []
        for n, q in enumerate(pending, 1):
            items.append(q.result())
            if n % 500 == 0:
                print(n, flush=True)
    data = encode(
        dict(
            plan=sha((work / "plan.json").read_bytes()),
            program=sha(Path(__file__).read_bytes()),
            entries=list(reversed(items)),
        )
    )
    write(output / "prepared.json", data)
    print("prepared", len(items), sha(data))


def verify(row, proof):
    require(
        all(row[k] == proof[k] for k in ("case", "source", "parent", "engine"))
        and row["rankingEligible"] is False,
        "foreign source, work item or runtime",
    )
    coords = set()
    first = (days.cold.tier(row["case"][2]) - 1) * 5
    for obs in row["rows"]:
        rep = obs["rep"]
        require(
            rep in (0, 1) and [obs["seed"], obs["train"]] == (proof["second"] if rep else [870251, 290117]),
            "unknown batch or seed",
        )
        coords.add((obs["day"], obs["team"], rep))
    require(
        len(row["rows"]) == 20
        and coords == {(i, t, j) for i in range(first, first + 5) for t in BOTH for j in (0, 1)},
        "missing, repeated, or re-labelled calendar row",
    )


def proofs(work, path):
    doc = json.loads(path.read_bytes())
    plan = json.loads((work / "plan.json").read_bytes())
    require(
        doc["program"] == sha(Path(__file__).read_bytes())
        and doc["plan"] == sha((work / "plan.json").read_bytes())
        and [p["case"] for p in doc["entries"]] == plan["cases"],
        "missing or stale regenerated receipts",
    )
    return {tuple(x["case"]): x for x in doc["entries"]}


def check_order(work, cards, evidence, out):
    import tempfile

    require(not out.is_relative_to(ROOT) and not out.exists(), "fresh verification output required")
    plan = json.loads((work / "plan.json").read_bytes())
    items = proofs(work, evidence)
    choices = {}
    for task, proof in items.items():
        choices.setdefault((proof["parent"], task[-1] >= 11), task)
    selected = set(choices.values())
    for actor, lv in [("Fighter", 5), ("Warlock", 7), ("Bard", 12), ("Wizard", 17), ("Artificer", 14)]:
        if (actor, "same", lv) in items:
            selected.add((actor, "same", lv))
    results = []
    with tempfile.TemporaryDirectory(dir=out.parent) as temp, days.cold.Cold(Path(temp)) as ctx:
        for task in sorted(selected):
            data = days.run_case(
                ctx, task, cards / str(task[2]) / "named", plan["samples"], plan["screen"], True
            )
            verify(json.loads(encode(data)), items[task])
            data["checkedOrder"] = False
            raw = gzip.decompress(days.row_path(work, task).read_bytes())
            require(raw == encode(data), "different observations under reverse/legacy replay")
            results.append(dict(case=task, hash=sha(raw), engine=items[task]["engine"]))
            print(task, flush=True)
    write(out, encode(dict(results=results, prepared=sha(evidence.read_bytes()), rankingEligible=False)))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("inputs", "order"))
    p.add_argument("--workers", type=int, default=1)
    for name in ("cards", "work", "out", "index", "evidence"):
        p.add_argument("--" + name, type=Path, required=name not in ("index", "evidence"))
    a = p.parse_args()
    if a.mode == "inputs":
        require(a.index is not None, "source index required")
        prepare(a.index, a.cards, a.work, a.out.resolve(), a.workers)
    else:
        require(a.evidence is not None, "input receipts required")
        check_order(a.work, a.cards, a.evidence, a.out.resolve())
