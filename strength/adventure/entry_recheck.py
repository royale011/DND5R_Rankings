"""Test the unchanged response rules at ordinary pace with two other reinforcement schedules."""

import argparse
import json
import multiprocessing
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import door_feedback as trial
from .field_profiles import _pin, physical_set, require
from .live_pilot import sha, write
from .validation import digest, encode, verify_bundle

SEEDS = (1152601, 1183751)
N = 32


def conditions():
    original = {tuple(sorted(row[3].items())) for row in trial.exits.inputs()}
    for variant in ("early", "book"):
        for first in SEEDS:
            for seed in range(first, first + N):
                case = dict(variant=variant, pace="ordinary", returnFixture="expedition", seed=seed)
                require(tuple(sorted(case.items())) not in original, "overlapping probe")
                yield ("clear", "extra", variant, case, None)


def summarize(rows):
    report = {}
    for variant in ("early", "book"):
        for first in SEEDS:
            arms = [r for r in rows if r["choice"] == variant and first <= r["seed"] < first + N]
            previous = [
                dict(group=r["group"], choice=variant, seed=r["seed"], reinterpreted={"parts": r["parts"]})
                for r in arms
                if r["mode"] == "repeat"
            ]
            require([r["seed"] for r in previous] == list(range(first, first + N)), "incomplete sample")
            counts = trial.verify(previous, arms)
            for key in trial.POLICIES[1:]:
                paired = [r for r in arms if r["mode"] == key]
                baseline = [r for r in arms if r["mode"] == "repeat" and r["attempts"]]
                require(
                    len(paired) == len(baseline)
                    and all(
                        x["attempts"][0] == y["attempts"][0] for x, y in zip(paired, baseline, strict=True)
                    ),
                    "different intervention point",
                )
                counts[key].update(
                    baselineEntries=sum(r["parts"]["entrance"] is True for r in baseline),
                    baselineReturns=sum(r["parts"]["withdrawal"] is True for r in baseline),
                    allOutside=sum(r["aliveOutside"] == 4 for r in paired),
                )
            report[f"{variant}/{first}"] = counts
    return report


def run(base, work, workers):
    require(not work.exists() and not work.is_relative_to(trial.ROOT), "new external workspace required")
    doc = json.loads((base / "feedback.json").read_bytes())
    bundles = {tuple(key.split("/")): base / address for key, address in doc["editions"].items()}
    require(
        all(sha((trial.HERE / name).read_bytes()) == v for name, v in doc["program"].items()),
        "changed policy",
    )
    for folder in bundles.values():
        verify_bundle(folder, folder.name)
    script = base / "regroup.mjs"
    require(sha(script.read_bytes()) == doc["referee"], "different referee")
    tasks = list(conditions())
    work.mkdir(parents=True)
    with ProcessPoolExecutor(
        workers,
        mp_context=multiprocessing.get_context("spawn"),
        initializer=_pin,
        initargs=(physical_set(workers),),
    ) as pool:
        jobs = [pool.submit(trial.rerun, bundles, script, tasks[i : i + 4]) for i in range(0, len(tasks), 4)]
        rows = [r for t in jobs for r in t.result()]
    write(work / "additional.jsonl", b"".join(encode(r) + b"\n" for r in rows))
    result = dict(
        rankEligible=False,
        controllers=doc["editions"],
        program=sha(Path(__file__).read_bytes()),
        inputs=digest(tasks),
        observations=digest(rows),
        groups=summarize(rows),
    )
    write(work / "additional.json", encode(result))
    print(len(rows), digest(result))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--workers", type=int, default=4)
    a = p.parse_args()
    run(a.base.resolve(), a.work.resolve(), a.workers)
