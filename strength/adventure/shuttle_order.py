"""Vary only the guard's legal initiative result. Do not reroll anyone else.
The inner comparison preserves PC order, including first aid and death saves.
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from . import shuttle_reaction as ready
from . import shuttle_repeat as confirm
from . import shuttle_trials as day
from .contest_audit import face
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

OPTIONS = ("signal", "hostile")


def seats(row):
    """Equal totals lose ties. Magnitude is only used to insert the guard."""
    old = face(row["seed"], "guard")
    units = row["battle"]["combat"]["order"]
    groups = defaultdict(list)
    for n in range(1, 21):
        groups[sum(t["total"] >= n + 2 for t in units)].append(n)

    def doctors(value):
        return sum(
            t["total"] >= value + 2
            for t in units
            if t["role"] in ("pilot", "guide", "second")
        )

    for i, group in sorted(groups.items()):
        trial = old if old in group else group[0]
        yield i, trial, group, doctors(old) == doctors(trial)


def inputs(views):
    for (m, _, native, earlier), (k, _, backup, later) in zip(
        day.groups(), confirm.groups(), strict=True
    ):
        require((m, native) == (k, backup), "different programs")
        cases = []
        for q, r in zip(earlier + later, views[m], strict=True):
            require(
                q["world"]["seed"] == r["seed"] and r["mode"] == m,
                "different encounter",
            )
            if not day.terms(r):
                continue
            for _, die, _, _ in seats(r):
                for plan in OPTIONS:
                    j = day.request(q, "secure")
                    j["world"]["situation"].update(cue=plan, guardTest=die)
                    cases.append(j)
        yield m, native, cases


def controls(first, check):
    a, uids = confirm.packages(first)
    require(
        a == digest(day.plan())
        and json.loads((check / "complete.json").read_bytes())[0]
        == digest(confirm.label()),
        "incomplete controls",
    )
    return {
        m: [
            r
            for folder, uid in ((first, uids[m]), (check, m + "-hold"))
            for i in range(0, 512, 64)
            for r in json.loads((folder / f"{uid}-{i}.json").read_bytes())[2]
        ]
        for m in uids
    }


def bind(files):
    ready.install(
        files,
        "shuttle_dock.mjs",
        [
            ("face: faces(seed, 'guard'),", "face: h.situation.guardTest,"),
            (
                "    guard.total =",
                "    assert.ok(Number.isInteger(guard.face)&&guard.face>=1&&guard.face<=20);\n    guard.total =",
            ),
        ],
    )


def plan():
    return {
        "rankEligible": False,
        "parent": confirm.label(),
        "options": list(OPTIONS),
        "faces": list(range(1, 21)),
        "partition": "same PC turn order, then all distinct insertions",
        "windows": "no regular enemy turn after signal and before the Wizard's next turn",
        "source": sha((HERE / "shuttle_order.py").read_bytes()),
    }


def run(first, cue, check, path, workers):
    require(
        not path.is_relative_to(ROOT)
        and not any(path.is_relative_to(v) for v in (first, cue, check))
        and not (path / "complete.json").exists(),
        "external fresh target required",
    )
    a, uids = confirm.packages(cue)
    require(a == digest(ready.label(False)), "wrong cue study")
    views = controls(first, check)
    path.mkdir(exist_ok=True, parents=True)
    label = plan()
    if not (path / "plan.json").exists():
        write(path / "plan.json", encode(label))
    require(
        (path / "plan.json").read_bytes() == encode(label),
        "different conditional comparison",
    )
    scans = []
    for mode, native, jobs in inputs(views):
        uid = uids[mode]
        verify_bundle(cue / uid, uid)
        ready.clone(cue, path, native)
        files = day.child.source.earlier.branch.trials.first.parent.reach_edition.load(
            cue / uid
        )
        bind(files)
        home = ready.seal(path, files)
        receipts = []
        for i in range(0, len(jobs), 64):
            batch = jobs[i : i + 64]
            part = path / f"{home.name}-{i}.json"
            if not part.exists():
                records = day.driver.jobs(
                    [*day.driver.NODE, str(home / "contest_observer.mjs")],
                    batch,
                    workers,
                    1,
                )
                write(part, encode([digest(batch), digest(records), records]))
            x, y, v = json.loads(part.read_bytes())
            require(
                x == digest(batch) and y == digest(v) and len(v) == len(batch),
                "wrong order or case",
            )
            receipts.append([x, y])
            print(mode, i + len(v), flush=True)
        scans.append([mode, home.name, receipts])
    write(path / "complete.json", encode([digest(label), scans]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("first", "cue", "check", "path"):
        p.add_argument(name, type=Path)
    p.add_argument("--workers", type=int, default=1)
    o = p.parse_args()
    run(
        o.first.resolve(),
        o.cue.resolve(),
        o.check.resolve(),
        o.path.resolve(),
        o.workers,
    )
