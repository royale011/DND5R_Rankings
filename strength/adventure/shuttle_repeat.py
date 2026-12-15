"""Independent openings after fixing the turn-order comparison. Lanes do not receive the comparison."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import shuttle_reaction as ready
from . import shuttle_trials as day
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

FRESH = day.eligible(143812001, 512)
ARMS = ("secure", "signal", "hostile")


def groups():
    for m, base, native, old in day.groups():
        require(
            {q["world"]["seed"] for q in old}.isdisjoint(FRESH)
            and len(set(FRESH)) == 512,
            "shared test seeds",
        )
        pool = []
        for seed in FRESH:
            q = deepcopy(old[0])
            q["label"] = "guard-check"
            q["world"]["seed"] = seed
            pool.append(q)
        yield m, base, native, pool


def label():
    return {
        "rankEligible": False,
        "first": day.plan(),
        "second": ready.label(False),
        "holdout": list(FRESH),
        "split": "any regular enemy turn between the guard and the Wizard",
        "script": sha((HERE / "shuttle_repeat.py").read_bytes()),
    }


def packages(path):
    pin, versions = json.loads((path / "complete.json").read_bytes())
    return pin, {name: key for name, key, _ in versions}


def selection(pool, controls, option):
    require(option in ARMS, "unknown order")
    jobs = []
    for q, r in zip(pool, controls, strict=True):
        if not day.terms(r):
            continue
        j = day.request(q, "secure")
        if option != "secure":
            j["world"]["situation"]["cue"] = option
        jobs.append(j)
    return jobs


def run(first, second, work, workers):
    require(
        not work.is_relative_to(ROOT)
        and not work.is_relative_to(first)
        and not work.is_relative_to(second)
        and not (work / "complete.json").exists(),
        "external unshared outputs",
    )
    h, a = packages(first)
    g, b = packages(second)
    require(
        h == digest(day.plan()) and g == digest(ready.label(False)), "changed parent"
    )
    work.mkdir(exist_ok=True, parents=True)
    protocol = label()
    if not (work / "plan.json").exists():
        write(work / "plan.json", encode(protocol))
    require((work / "plan.json").read_bytes() == encode(protocol), "changed comparison")
    records = []

    def play(name, source, uid, jobs):
        stamps = []
        result = []
        for i in range(0, len(jobs), 64):
            p = work / f"{name}-{i}.json"
            batch = jobs[i : i + 64]
            if not p.exists():
                series = day.driver.jobs(
                    [*day.driver.NODE, str(source / uid / "contest_observer.mjs")],
                    batch,
                    workers,
                    1,
                )
                write(p, encode([digest(batch), digest(series), series]))
            x, y, rows = json.loads(p.read_bytes())
            require(
                x == digest(batch) and y == digest(rows) and len(batch) == len(rows),
                "different follow-up",
            )
            result.extend(rows)
            stamps.append([x, y])
            print(name, len(result), flush=True)
        records.append([name, uid, stamps])
        return result

    for mode, _, native, pool in groups():
        for v, p in (
            (first, a[mode]),
            (first, native),
            (second, b[mode]),
            (second, native),
        ):
            verify_bundle(v / p, p)
        base = play(
            mode + "-hold", first, a[mode], [day.request(q, "hold") for q in pool]
        )
        for option in ARMS:
            path, uid = (first, a[mode]) if option == "secure" else (second, b[mode])
            play(mode + "-" + option, path, uid, selection(pool, base, option))
    write(work / "complete.json", encode([digest(protocol), records]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("first", type=Path)
    p.add_argument("second", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.first.resolve(), a.second.resolve(), a.work.resolve(), a.workers)
