"""Fixed first trip. A declared second trip can only begin after two volunteers."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import contest_report as archive
from . import shore_cargo_report as parent
from . import shuttle_edition as child
from . import stone_days as driver
from .contest_trials import eligible
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

FRESH = eligible(120211001, 128)
OPTIONS = ("rush", "relay", "secure")


def groups():
    versions = json.loads((parent.PUBLIC / "inputs.json").read_bytes())["versions"]
    for (mode, _, native, enable, jobs), (stamp, files, pin) in zip(
        child.source.requests(), versions, strict=True
    ):
        if not enable:
            continue
        require(
            len(jobs) == 384
            and digest(files) == stamp
            and not {q["world"]["seed"] for q in jobs}.intersection(FRESH),
            "mismatched openings",
        )
        fresh = []
        for seed in FRESH:
            x = deepcopy(jobs[0])
            x["world"]["seed"] = seed
            x["label"] = "shuttle-check"
            fresh.append(x)
        yield mode, stamp, native, jobs + fresh


def terms(row):
    m = row["relief"]["mission"]
    return bool(
        m
        and m["state"] == "back"
        and len(m["passengers"]) == 2
        and len(row["gestures"]) == 2
    )


def request(q, name):
    copy = deepcopy(q)
    copy["world"]["situation"]["shuttle"] = name
    return copy


def selection(active, jobs):
    # No lookup of the health of the missing volunteer. The player has
    # witnessed both requests and has already returned with one person.
    return [
        [request(q, opt) for q, r in zip(jobs, active, strict=True) if terms(r)]
        for opt in OPTIONS
    ]


def plan():
    return {
        "rankEligible": False,
        "prior": sha((parent.PUBLIC / "summary.json").read_bytes()),
        "orders": list(OPTIONS),
        "pin": {
            n: sha((HERE / n).read_bytes())
            for n in ("shuttle_trials.py", "shuttle_edition.py", "shuttle_dock.mjs")
        },
        "batch": [[m, v, n, digest(j)] for m, v, n, j in groups()],
    }


def run(root, path, workers):
    require(
        not path.is_relative_to(ROOT)
        and not path.is_relative_to(root)
        and not (path / "complete.json").exists(),
        "new external path required",
    )
    path.mkdir(exist_ok=True, parents=True)
    info = plan()
    if not (path / "plan.json").exists():
        write(path / "plan.json", encode(info))
    require(
        json.loads((path / "plan.json").read_bytes()) == info, "superseded protocol"
    )
    prior = archive.restore(parent.PUBLIC)
    published = []
    for m, base, native, jobs in groups():
        home = child.build(root, path, base, native)
        pins = []

        def play(tag, batch, home=home, m=m, pins=pins):
            part = path / (home.name + "-" + tag + ".json")
            if not part.exists():
                rows = driver.jobs(
                    [*driver.NODE, str(home / "contest_observer.mjs")],
                    batch,
                    workers,
                    1,
                )
                write(part, encode([digest(batch), digest(rows), rows]))
            a, b, rows = json.loads(part.read_bytes())
            require(
                a == digest(batch) and b == digest(rows) and len(rows) == len(batch),
                "wrong run",
            )
            print(m, tag, len(rows), flush=True)
            pins.append([tag, a, b])
            return rows

        controls = []
        for i in range(0, len(jobs), 64):
            controls.extend(
                play(str(i), [request(q, "hold") for q in jobs[i : i + 64]])
            )
        for r, old in zip(controls[:384], prior[m + "-1"], strict=True):
            require(
                {**old, "shuttle": r["shuttle"]} == r and not r["shuttle"]["terms"],
                "changed established result",
            )
        for option, batch in zip(OPTIONS, selection(controls, jobs), strict=True):
            play(option, batch)
        verify_bundle(home, home.name)
        published.append([m, home.name, pins])
    write(path / "complete.json", encode([digest(info), published]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("base", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.base.resolve(), a.work.resolve(), a.workers)
