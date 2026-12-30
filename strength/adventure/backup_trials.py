"""Freeze the two mission briefs and the support orders before observing the new panel."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import attempt_report as prior
from . import attempt_trials as first
from . import backup_edition as edition
from . import split_trials as split
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

FRESH = split.contest.eligible(89251101, 64)
require(
    set(FRESH).isdisjoint(set(split.ORIGINAL) | set(split.FRESH)),
    "overlapping confirmation",
)
ORDERS = ("stay", "observe", "overdue", "standard", "cover", "follow")


def arms(briefed):
    # The extra briefing simply gives a displacement. No sensor is running.
    return ("stay", "overdue", "cover", "follow") if briefed else ORDERS


def groups(pilot=False):
    index = json.loads((prior.PUBLIC / "inputs.json").read_bytes())
    require(index["plan"] == edition.parent.label(), "different base")
    for (mode, ref, jobs), spec in zip(first.groups(), index["groups"], strict=True):
        require(
            [mode, ref] == spec[:2]
            and digest(jobs) == spec[4]
            and digest({**spec[6], **spec[10]}) == spec[7],
            "unknown edition",
        )
        roster = [q for q in jobs if q["world"]["situation"]["rescue"] == "courier"]
        for seed in FRESH:
            q = deepcopy(roster[0])
            q["world"]["seed"] = seed
            q["label"] = "confirmation"
            roster.append(q)
        require(
            len(roster) == len({r["world"]["seed"] for r in roster}) == 256,
            "lost opener",
        )
        requests = []
        for briefed in (False, True):
            for order in arms(briefed):
                # No support caster on the replacement roster. No one in
                # this arm can start a rescue jump. Run both staffing orders.
                if ref and not pilot and order not in ("stay", "follow"):
                    continue
                for i, raw in enumerate(roster):
                    if pilot and i not in (0, 1, 6, 42, 128, 139):
                        continue
                    job = deepcopy(raw)
                    w = job["world"]
                    w["survey"] = briefed
                    w["situation"].update(
                        backup=order,
                        formation="team" if order == "follow" else "pair",
                        form=False,
                    )
                    if order != "follow":
                        job["policy"]["caster"] = "warlock"
                    requests.append(job)
        yield mode, ref, spec[7], spec[3], requests


def protocol(pilot):
    return {
        "pilot": pilot,
        "rankEligible": False,
        "inputs": [
            [m, c, uid, native, digest(jobs)]
            for m, c, uid, native, jobs in groups(pilot)
        ],
        "files": {
            k: sha((HERE / k).read_bytes())
            for k in ("backup_edition.py", "backup_trials.py", *edition.FILES)
        },
        "parent": sha((prior.PUBLIC / "summary.json").read_bytes()),
    }


def run(source, path, workers, pilot=False):
    require(
        not path.is_relative_to(ROOT)
        and not path.is_relative_to(source)
        and not (path / "completed.json").exists(),
        "isolated study required",
    )
    path.mkdir(exist_ok=True, parents=True)
    plan = protocol(pilot)
    note = path / "plan.json"
    if not note.exists():
        write(note, encode(plan))
    require(note.read_bytes() == encode(plan), "changed plan")
    groups_done = []
    for mode, ref, uid, native, jobs in groups(pilot):
        prog = edition.build(source, path, uid, native)
        pins = []
        for i in range(0, len(jobs), 64):
            batch = jobs[i : i + 64]
            file = path / f"{prog.name}-{i}.json"
            if not file.exists():
                played = first.driver.jobs(
                    [*first.driver.NODE, str(prog / "contest_observer.mjs")],
                    batch,
                    workers,
                    2 if ref else 1,
                )
                write(file, encode([digest(batch), digest(played), played]))
            a, b, values = json.loads(file.read_bytes())
            require(
                a == digest(batch)
                and b == digest(values)
                and len(batch) == len(values),
                "changed results",
            )
            pins.append(b)
            print(
                mode,
                ref,
                i + len(batch),
                batch[0]["world"]["situation"]["backup"],
                sum(v["vane"] is True for v in values),
                flush=True,
            )
        verify_bundle(prog, prog.name)
        groups_done.append([mode, ref, prog.name, pins])
    write(path / "completed.json", encode([digest(plan), groups_done]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    a = p.parse_args()
    run(a.source.resolve(), a.out.resolve(), a.workers, a.pilot)
