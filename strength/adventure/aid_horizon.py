"""Factor the published return plan by starting preparation, book, rest and route."""

import argparse
import json
from itertools import product
from pathlib import Path

from . import aid_edition as ed
from . import relief_response as study
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

FIRST = (6077789, 6199933)
SETUPS = tuple(
    product(
        ("standard", "locks", "recon"),
        ("carried", "lodging"),
        (False, True),
        (False, True),
    )
)


def requests():
    jobs = []
    for base in FIRST:
        for offset in range(16):
            (template,) = [
                q
                for q in study.trials.original.cases(base + offset)
                if q["label"] == "screened"
            ]
            for opening, book, rest, survey in SETUPS:
                label = "-".join(
                    (
                        opening,
                        book,
                        "rest" if rest else "skip",
                        "map" if survey else "eye",
                    )
                )
                field = dict(template["world"]["field"], opening=opening, book=book)
                jobs.append(
                    {
                        "label": label,
                        "world": dict(template["world"], survey=survey, field=field),
                        "policy": dict(template["policy"], rest=rest),
                    }
                )
    return jobs


def execute(work, workers):
    require(
        not work.is_relative_to(ROOT) and not (work / "horizon.json").exists(),
        "external directory required",
    )
    parent = json.loads((work / "runs.json").read_bytes())
    tasks = requests()
    results = {}
    for arm in ed.ARMS:
        key = "seat-" + arm
        h = parent["cases"][key]["edition"]
        case = work / h
        verify_bundle(case, h)
        print(arm, len(tasks), h, flush=True)
        rows = study.launch.jobs(
            [*study.launch.NODE, str(case / "verify.mjs"), str(case)], tasks, workers, 3
        )
        verify_bundle(case, h)
        write(work / ("road-" + arm + ".jsonl"), study.launch.lines(rows))
        results[arm] = {"edition": h, "records": digest(rows)}
    write(
        work / "horizon.json",
        encode(
            {
                "schedule": digest(tasks),
                "parent": digest(parent),
                "cases": results,
                "rankEligible": False,
            }
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    arg = p.parse_args()
    execute(arg.work.resolve(), arg.workers)
