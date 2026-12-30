"""A second audible event after inspection of the lock. Include every opening.
The conditional experiments are scheduled only by cues in the common prefix."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import cove_hinge as hinge
from . import cove_watch_report as previous
from . import stone_days as driver
from . import treasury_edition as edition
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

FIRST = hinge.song.focus.FRESH
NEW = 208911001
COUNT = 32
OPTIONS = {
    "stay": ("stay", "around", 0, "one", False),
    "walk": ("walk", "around", 0, "one", False),
    "dash": ("rush", "around", 0, "one", False),
    "low": ("rush", "climb", 0, "one", False),
    "clear": ("rush", "clear", 0, "one", False),
    "late": ("rush", "climb", 6, "one", False),
    "hold": ("walk", "around", 0, "one", True),
    "pair": ("rush", "climb", 0, "pair", False),
    "step": ("walk", "climb", 0, "one", False),
    "wide": ("rush", "around", 0, "pair", False),
}


def settings(name):
    speed, floor, delay, staff, wait = OPTIONS[name]
    return {"speed": speed, "floor": floor, "delay": delay, "staff": staff}, wait


def declare(q, case):
    j = deepcopy(q)
    config, wait = settings(case)
    j["world"]["situation"]["west"]["response"] = config
    j["policy"]["wait"] = wait
    return j


def schedule():
    saved = json.loads((previous.PUBLIC / "inputs.json").read_bytes())["runs"]["door"]
    for (m, ref, _, native, raw), (mode, side, _, uid, files, *_) in zip(
        hinge.batches(False), saved, strict=True
    ):
        require(
            m == mode and ref == side and uid == digest(files),
            "unpaired earlier program",
        )
        base = [q for q in raw if q["world"]["situation"]["west"]["door"] == "cue"]
        extra = []
        for seed in range(NEW, NEW + COUNT):
            for template in base[:4]:
                q = deepcopy(template)
                q["world"]["seed"] = seed
                extra.append(q)
        jobs = base + extra
        require(
            len(jobs) == 8 * COUNT and len({key(q) for q in jobs}) == len(jobs),
            "wrong openings",
        )
        yield m, ref, uid, native, jobs


def key(q):
    v = q["world"]
    return v["seed"], q["policy"]["veil"], bool(q["policy"]["gift"])


def eligible(row):
    # No read of the outcome, cargo, route home, or events after the swing.
    log = row["log"]
    for event in log["contacts"]:
        if event["key"] != "swing":
            continue
        if any(t[-1] for t in event["senses"]):
            return None
        second = {x[0] for x in event["senses"] if x[3]}
        for look in log["looks"]:
            cue = look["cue"]
            if (
                look["at"] > event["at"]
                or look["result"]
                or cue["key"] != "pick"
                or cue["at"] >= event["at"]
            ):
                continue
            click = next(
                v
                for v in log["contacts"]
                if v["at"] == cue["at"] and v["key"] == "pick"
            )
            prior = [x[0] for x in click["senses"] if x[3]]
            current = [x[0] for x in event["senses"] if x[3]]
            both = [g for g in prior if g in second]
            if both:
                return {
                    "prior": click["at"],
                    "when": event["at"],
                    "search": look["at"],
                    "before": prior,
                    "now": current,
                    "eligible": both,
                }
        return None
    return None


def conditions(schedules, controls):
    which = {
        (side, key(q))
        for m, side, _, _, jobs in schedules
        for q, r in zip(jobs, controls[m, side], strict=True)
        if eligible(r)
    }
    for m, side, parent, native, jobs in schedules:
        samples = [
            (case, declare(q, case))
            for q in jobs
            for case in OPTIONS
            if case != "stay" and (case == "walk" or (side, key(q)) in which)
        ]
        yield m, side, parent, native, samples


def plan():
    return {
        "rankEligible": False,
        "previous": sha((previous.PUBLIC / "summary.json").read_bytes()),
        "orders": list(OPTIONS),
        "programs": {
            n: sha((HERE / n).read_bytes())
            for n in (*edition.FILES, "treasury_edition.py", "treasury_trials.py")
        },
        "batches": [
            [m, ref, uid, native, digest(qs)] for m, ref, uid, native, qs in schedule()
        ],
    }


def execute(base, work, workers):
    require(
        not work.is_relative_to(ROOT)
        and not work.is_relative_to(base)
        and not (work / "complete.json").exists(),
        "fresh external directory",
    )
    work.mkdir(exist_ok=True, parents=True)
    spec = plan()
    if not (work / "plan.json").exists():
        write(work / "plan.json", encode(spec))
    require((work / "plan.json").read_bytes() == encode(spec), "different protocol")
    records = []
    versions = {}
    controls = {}
    groups = list(schedule())

    def play(label, m, side, engine, requests):
        seals = []
        rows = []
        for i in range(0, len(requests), 64):
            qs = requests[i : i + 64]
            p = work / f"{label}-{engine.name}-{i}.json"
            if not p.exists():
                tmp = driver.jobs(
                    [*driver.NODE, str(engine / "cove_west_run.mjs")], qs, workers, 1
                )
                write(p, encode([digest(qs), digest(tmp), tmp]))
            x, y, v = json.loads(p.read_bytes())
            require(
                x == digest(qs) and y == digest(v) and len(qs) == len(v),
                "different outputs",
            )
            seals.append([x, y])
            rows.extend(v)
            print(label, m, side, len(rows), len(requests), flush=True)
        verify_bundle(engine, engine.name)
        records.append([label, m, side, engine.name, seals])
        return rows

    for m, ref, uid, native, jobs in groups:
        engine = edition.build(base, work, uid, native)
        versions[m, ref] = engine
        controls[m, ref] = play(
            "base", m, ref, engine, [declare(q, "stay") for q in jobs]
        )
    for m, ref, uid, native, samples in conditions(groups, controls):
        play("move", m, ref, versions[m, ref], [q for _, q in samples])
    write(work / "complete.json", encode([digest(spec), records]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("base", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    execute(a.base.resolve(), a.work.resolve(), a.workers)
