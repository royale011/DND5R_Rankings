"""Check a conditional hour separately from a paid, authorised short rest."""

import argparse
import json
from pathlib import Path

from . import contest_report, split_report, split_trials
from . import stone_days as driver
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, write
from .split_audit import raid
from .validation import digest, verify_bundle

PUBLIC = split_report.PUBLIC.parent / "split-rest-20261214.csv"


def after(slots, maximum, *, book, used, hp, uninterrupted):
    """A level 10 Wizard has five levels of recovery. Only count potential doors."""
    doors = sum(slots[3:5])
    if (
        book
        and hp > 0
        and not used
        and uninterrupted
        and any(a < b for a, b in zip(slots[3:5], maximum[3:5], strict=True))
    ):
        return doors + 1
    return doors


def render(work, workers):
    index = json.loads((split_report.PUBLIC / "inputs.json").read_bytes())
    data = contest_report.restore(split_report.PUBLIC)
    result = [
        [
            "rule",
            "cohort",
            "seed",
            "firstAt",
            "checkedAt",
            "previousShortRests",
            "book",
            "recoveryUnused",
            "liveRestOffered",
            "now",
            "ifInterrupted",
            "ifFullHour",
            "earliestFinishFromCheck",
            "beforeNight",
        ]
    ]
    for group, (mode, control, watch, jobs) in zip(
        index["groups"], split_trials.batches(), strict=True
    ):
        if control or not watch:
            continue
        edition = group["edition"]
        require(
            group["mode"] == mode
            and group["choices"] == digest(jobs)
            and group["records"] == digest(data[edition])
            and digest(group["files"]) == edition,
            "different openings",
        )
        verify_bundle(work / edition, edition)
        verify_bundle(work / group["native"], group["native"])
        pairs = [
            (q, r)
            for q, r in zip(jobs, data[edition], strict=True)
            if r["relief"]["plan"] == "courier"
            and len(r["travel"]) == 3
            and r["rally"]["first"]["caster"] == "wizard"
        ]
        command = [*driver.NODE, str(HERE / "split_rest.mjs"), str(work / edition)]
        readings = driver.jobs(command, [q for q, r in pairs], workers, 1)
        for (_, r), v in zip(pairs, readings, strict=True):
            lead = next(t for t in r["slots"] if t[0] == "wizard")
            first = r["rally"]["first"]
            require(
                (v["seed"], v["first"], v["ending"])
                == (r["seed"], first, r["battle"]["ending"])
                and v["here"] == lead[6] == "cove"
                and v["slots"] == lead[5] == first["ability"]["slots"]
                and v["hp"] == lead[2] > 0
                and v["prepared"]
                and v["used"] == first["ability"]["recoveryUsed"],
                "not the actual survivor",
            )
            settings = {"book": v["holdsBook"], "hp": v["hp"], "used": v["used"]}
            current = first["remaining"]
            interrupted, full = [
                after(v["slots"], lead[4], **settings, uninterrupted=b)
                for b in (False, True)
            ]
            require(
                current == interrupted and full == sum((v["after"] or v["slots"])[3:]),
                "inconsistent recovery budget",
            )
            checked = v["ending"]["at"]
            result.append(
                [
                    mode,
                    r["label"],
                    v["seed"],
                    first["at"],
                    checked,
                    v["previous"],
                    v["holdsBook"],
                    not v["used"],
                    v["offered"],
                    current,
                    interrupted,
                    full,
                    checked + 3600,
                    checked + 3600 < raid.NIGHT,
                ]
            )
    return table(result)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("--out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    out = render(args.work.resolve(), args.workers)
    if args.out:
        require(
            not args.out.exists() and not args.out.resolve().is_relative_to(ROOT),
            "fresh external path required",
        )
        write(args.out, out)
    else:
        require(PUBLIC.read_bytes() == out, "conditional resource table changed")
    print(len(out.splitlines()) - 1, "conditional observations")
