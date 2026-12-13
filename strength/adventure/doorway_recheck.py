"""Rebuild all prior front-door samples, including post-failure responses."""

import argparse
import json
import multiprocessing
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import (
    door_feedback as old,
    entry_recheck as additional,
    mountain_positions as movement,
)
from .field_profiles import _pin, physical_set, require
from .live_pilot import ROOT, HERE, sha, write
from .retreat_risk import REFERENCE
from .validation import digest, encode, verify_bundle


def read(name):
    return list(
        map(json.loads, (REFERENCE / (name + ".jsonl")).read_bytes().splitlines())
    )


def compare(previous, current):
    def key(r):
        return tuple(r[k] for k in ("group", "choice", "seed", "mode"))

    left = {key(r): r for r in previous}
    require(len(previous) == len(left) == len(current), "missing policy response")
    changes = Counter()
    shifted = []
    for row in current:
        identity = key(row)
        require(identity in left, "new policy response")
        parent = left.pop(identity)
        require(parent.keys() == row.keys(), "different comparison scope")
        diff = [k for k in row if parent[k] != row[k]]
        changes.update(diff)
        if diff:
            shifted.append(
                dict(
                    key=identity,
                    fields=sorted(diff),
                    previous=parent["events"],
                    current=row["events"],
                )
            )
    require(not left, "missing treatment")
    return dict(
        rows=len(current), sha=digest(current), differences=changes, changed=shifted
    )


def run(base, work, workers):
    require(
        not work.exists() and not work.resolve().is_relative_to(ROOT), "use new scratch"
    )
    info = json.loads((REFERENCE / "feedback.json").read_bytes())
    script = base / "regroup.mjs"
    require(sha(script.read_bytes()) == info["referee"], "changed referee")
    paths = {
        tuple(k.split("/")): movement.revise(base / v, work, v)
        for k, v in info["editions"].items()
    }
    tasks = [*old.exits.inputs(), *additional.conditions()]
    prior = [*read("feedback"), *read("additional")]
    plan = dict(
        inputs=digest(tasks),
        previous=digest(prior),
        referee=info["referee"],
        code={
            p.name: sha(p.read_bytes())
            for p in (
                Path(__file__),
                Path(old.__file__),
                Path(movement.__file__),
                movement.MODULE,
            )
        },
        outputs={"/".join(k): v.name for k, v in paths.items()},
        rankEligible=False,
    )
    write(work / "plan.json", encode(plan))
    batches = []
    for entry in tasks:
        if not batches or len(batches[-1]) == 4 or entry[0] != batches[-1][0][0]:
            batches.append([])
        batches[-1].append(entry)
    with ProcessPoolExecutor(
        workers,
        mp_context=multiprocessing.get_context("spawn"),
        initializer=_pin,
        initargs=(physical_set(workers),),
    ) as pool:
        jobs = [pool.submit(old.rerun, paths, script, b) for b in batches]
        records = []
        for i, job in enumerate(jobs):
            batch = job.result()
            write(work / f"runs/{i}.json", encode(batch))
            records.extend(batch)
    for path in paths.values():
        verify_bundle(path, path.name)
    require(
        sha(script.read_bytes()) == plan["referee"]
        and all(sha((HERE / k).read_bytes()) == v for k, v in plan["code"].items()),
        "runtime drift",
    )
    before = [r for r in records if r["group"] != "extra"]
    after = [r for r in records if r["group"] == "extra"]
    out = dict(
        plan=plan,
        initial=old.verify(read("exit"), before),
        additional=additional.summarize(after),
        comparison=compare(prior, records),
    )
    write(work / "recheck.json", encode(out))
    altered = {tuple(r["key"]) for r in out["comparison"]["changed"]}
    revised = [
        r for r in records if (r["group"], r["choice"], r["seed"], r["mode"]) in altered
    ]
    write(work / "changes.json", encode(revised))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    a = parser.parse_args()
    run(a.base, a.work, a.workers)
