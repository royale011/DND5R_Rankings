"""Cross every registered Bard opening with the same Guide checks on the entire admitted roster."""

import argparse
import json
from pathlib import Path

from . import harbor_pairs as pairs
from . import stone_days as driver
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle


def missing(picks):
    jobs = []
    for i, opening in enumerate(pairs.BATCHES):
        for j in range(6):
            for who in picks:
                for f in range(6):
                    if f != (j if i == 0 else 5 - j):
                        jobs.append(pairs.case(opening + j, who, "bard", f))
    return jobs


def execute(work, workers):
    require(
        not work.is_relative_to(ROOT) and not (work / "cross.json").exists(),
        "new external check",
    )
    matched = json.loads((work / "matched.json").read_bytes())
    hosts = json.loads((work / "teams.json").read_bytes())
    groups = {g["parent"]: g for g in matched["groups"] if g["placement"] == "original"}
    entries = []
    for g in hosts["groups"]:
        jobs = missing(g["subjects"])
        if not jobs:
            continue
        src = groups[g["edition"]]
        folder = work / src["edition"]
        print(len(jobs), folder.name, flush=True)
        verify_bundle(folder, folder.name)
        dest = work / ("cross-" + folder.name + ".jsonl")
        if dest.exists():
            rows = list(map(json.loads, dest.read_bytes().splitlines()))
        else:
            rows = driver.jobs(
                [*driver.NODE, str(folder / "verify.mjs"), str(folder)],
                jobs,
                workers,
                3,
            )
        require(
            len(rows) == len(jobs)
            and all(
                (r["seed"], r["team"]["subject"], r["team"]["partner"], r["label"])
                == (
                    q["world"]["seed"],
                    q["world"]["subject"],
                    q["world"]["partner"],
                    q["label"],
                )
                for q, r in zip(jobs, rows, strict=True)
            ),
            "incomplete cross",
        )
        verify_bundle(folder, folder.name)
        if not dest.exists():
            write(dest, driver.lines(rows))
        entries.append(
            {"edition": folder.name, "plan": digest(jobs), "records": digest(rows)}
        )
    write(
        work / "cross.json",
        encode({"entries": entries, "parent": digest(matched), "rankEligible": False}),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    execute(a.work.resolve(), a.workers)
