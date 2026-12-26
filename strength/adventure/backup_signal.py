"""Separate visible harm from a visible collapse. Do not report hidden death saves."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import backup_edition as child
from . import backup_trials as trials
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

EXTRA = trials.split.contest.eligible(95870001, 64)
OBSERVED = ("stay", "standard")


def requests():
    for m, ref, base, native, jobs in trials.groups():
        if ref:
            continue
        old = [
            q
            for q in jobs
            if q["world"]["situation"]["backup"] == "standard"
            and not q["world"]["survey"]
        ]
        require(
            len(old) == 256 and {q["world"]["seed"] for q in old}.isdisjoint(EXTRA),
            "repeated signal sample",
        )
        for test in (False, True):
            rows = []
            if test:
                rows.extend(deepcopy(old))
            for opt in (("standard",) if test else OBSERVED):
                for seed in EXTRA:
                    q = deepcopy(old[0])
                    q["world"]["seed"] = seed
                    q["label"] = "new-signal"
                    q["world"]["situation"]["backup"] = opt
                    rows.append(q)
            yield m, test, base, native, rows


def plan():
    return {
        "baseline": trials.protocol(False),
        "requests": [[m, t, digest(q)] for m, t, _, _, q in requests()],
        "parent": sha((HERE / "backup_signal.py").read_bytes()),
        "rankEligible": False,
    }


def build(root, path, base, native, test):
    verify_bundle(root / base, base)
    clone(root, path, native)
    files = trials.first.parent.reach_edition.load(root / base)
    child.bind(files)
    if test:
        install(
            files,
            "contest_day.mjs",
            [
                ("const [,,kind,id,,amount]=tape[i];", "const [,,kind,id]=tape[i];"),
                (
                    "if(kind!=='hit'||![pilot,scout].includes(id)||amount<=0)continue;",
                    "if(kind!=='down'||![pilot,scout].includes(id))continue;",
                ),
            ],
        )
    return seal(path, files)


def run(root, path, workers):
    require(
        not path.is_relative_to(ROOT)
        and not path.is_relative_to(root)
        and not (path / "complete.json").exists(),
        "use a new workspace",
    )
    path.mkdir(parents=True, exist_ok=True)
    before = plan()
    if not (path / "plan.json").exists():
        write(path / "plan.json", encode(before))
    require((path / "plan.json").read_bytes() == encode(before), "changed study")
    proofs = []
    for m, test, base, native, rows in requests():
        prog = build(root, path, base, native, test)
        pins = []
        for i in range(0, len(rows), 64):
            jobs = rows[i : i + 64]
            part = path / f"{prog.name}-{i}.json"
            if not part.exists():
                data = trials.first.driver.jobs(
                    [*trials.first.driver.NODE, str(prog / "contest_observer.mjs")],
                    jobs,
                    workers,
                    1,
                )
                write(part, encode([digest(jobs), digest(data), data]))
            x, pin, data = json.loads(part.read_bytes())
            require(
                digest(jobs) == x and digest(data) == pin and len(data) == len(jobs),
                "incorrect payment replay",
            )
            pins.append(pin)
            print(m, test, i + len(jobs), flush=True)
        proofs.append([m, test, prog.name, pins])
    write(path / "complete.json", encode([digest(before), proofs]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("original", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.original.resolve(), a.dest.resolve(), a.workers)
