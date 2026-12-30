"""Reproduce, replace one seat and repeat, before any objective is valued."""

import argparse
from pathlib import Path

from . import aid_edition as edition
from . import relief_response as study
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

EXTRA = (5680241, 5861407)
HELP = ("outside", "outside-watch")
RESERVE = ("reserve-wizard", "reserve-pact", "retain")


def schedule():
    original, later = study.conditions()
    replay = [x for x in original if x["label"] in study.TOPICS] + later
    seeds = list(dict.fromkeys(x["world"]["seed"] for x in replay))
    require(len(seeds) == 96 and len(replay) == 576, "changed old sample")
    seeds.extend(n + i for n in EXTRA for i in range(16))
    require(len(set(seeds)) == 128, "reused fresh seed")
    result = {}
    for speaker in edition.SPEAKERS:
        result[speaker] = [
            q
            for n in seeds
            for q in study.trials.original.cases(n)
            if q["label"]
            in (HELP if speaker == "delegate" else (*study.TOPICS, *RESERVE))
        ]
    require(
        [q for q in result["seat"] if q["label"] in study.TOPICS][:576] == replay,
        "not the same opening",
    )
    return result


def execute(work, workers):
    require(not work.is_relative_to(ROOT), "new external directory required")
    work.mkdir(parents=True, exist_ok=False)
    plan = schedule()
    child, branches = edition.build(work)
    index = {}
    for (speaker, arm), folder in branches.items():
        key = speaker + "-" + arm
        requests = plan[speaker]
        print(key, folder.name, len(requests), flush=True)
        rows = study.launch.jobs(
            [*study.launch.NODE, str(folder / "verify.mjs"), str(folder)],
            requests,
            workers,
            3,
        )
        require(
            all(
                (r["seed"], r["label"], r["witness"]["kind"])
                == (q["world"]["seed"], q["label"], arm)
                for q, r in zip(requests, rows, strict=True)
            ),
            "incomplete or unpaired execution",
        )
        verify_bundle(folder, folder.name)
        write(work / (key + ".jsonl"), study.launch.lines(rows))
        index[key] = {"edition": folder.name, "records": digest(rows)}
    verify_bundle(child, child.name)
    write(
        work / "runs.json",
        encode(
            {
                "schedule": digest(plan),
                "parent": edition.TAVERN,
                "native": child.name,
                "cases": index,
                "rankEligible": False,
            }
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("work", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    arg = parser.parse_args()
    execute(arg.work.resolve(), arg.workers)
