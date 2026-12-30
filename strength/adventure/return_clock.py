"""Paired deadline readings. The alternative never relaxes actual delivery."""

import argparse
from pathlib import Path

from . import aid_edition as old
from . import course_trials as trials
from . import stone_days as runner
from .course_party import PROFILE
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, write
from .validation import digest, encode, verify_bundle

SOURCE = "634416eca005c45000df9ee6545eb34956bf7948f07463afdf2df756cc1cd404"
PARENTS = {
    "Warlock": PROFILE,
    "Ref": "8b6ddf71bffddcd4c1d7b8b1215e89fd719edd424f49e757f4c786f012787090",
}
NIGHT = 61200
TAIL = 7200 + 600


def branch(day, work, arm):
    h = PARENTS[arm]
    path = day / h
    require(work == day, "keep sibling native bindings")
    files = {k: (path / k).read_bytes() for k in verify_bundle(path, h)}
    files["return_clock.mjs"] = (HERE / "return_clock.mjs").read_bytes()
    install(
        files,
        "verify.mjs",
        [
            (
                "import {verifyCourse}",
                "import {inspectReturn} from './return_clock.mjs';\nimport {verifyCourse}",
            ),
            (
                "route:verifyCourse(",
                "clock:inspectReturn({starts,end,party,installed,nightAt,hash}),route:verifyCourse(",
            ),
        ],
    )
    return old.seal(work, files)


def conditions(seed):
    usual = trials.cases(seed)[0]
    result = []

    def case(label, wait=0, opening="locks", rest=True, delay=0):
        field = dict(usual["world"]["field"], opening=opening)
        world = dict(usual["world"], field=field)
        fire = {"decline": True, "wait": wait} if wait else {"decline": False}
        if wait:
            world["prepareWater"] = False
        policy = dict(usual["policy"], fire=fire, rest=rest, returnDelay=delay)
        result.append({"label": label, "world": world, "policy": policy})

    case("normal")
    case("three", 10800)
    case("four", 14400)
    case("four-standard", 14400, "standard")
    case("four-skip", 14400, "standard", False)
    case("four-ready", 14400, "recon", False)
    case("four-ready-rest", 14400, "recon")
    case("five", 18000)
    # Explicit threshold controls after the first timed pilot. No timing prior.
    case("one-second", 14400, delay=6651)
    case("exact", 14400, delay=6652)
    case("at-hoard", 21060)
    return result


def requests():
    jobs = []
    for seed in (*trials.SEEDS[:8], *trials.SEEDS[16:24]):
        for q in conditions(seed):
            for extra in (0, TAIL):
                jobs.append(
                    dict(q, world=dict(q["world"], nightfall=NIGHT - 28800 + extra))
                )
    return jobs


def execute(day, workers):
    require(
        not day.is_relative_to(ROOT) and not (day / "deadlines.json").exists(),
        "external work required",
    )
    cases = requests()
    result = {}
    for arm in trials.ARMS:
        folder = branch(day, day, arm)
        print(arm, len(cases), folder.name, flush=True)
        rows = runner.jobs(
            [*runner.NODE, str(folder / "verify.mjs"), str(folder)], cases, workers, 2
        )
        verify_bundle(folder, folder.name)
        write(day / ("deadline-" + arm + ".jsonl"), runner.lines(rows))
        result[arm] = {"edition": folder.name, "records": digest(rows)}
    write(
        day / "deadlines.json",
        encode({"arms": result, "plan": digest(cases), "rankEligible": False}),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("day", type=Path)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    execute(args.day.resolve(), args.workers)
