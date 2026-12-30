"""Run the local decision in combat, before the caster knows the second trip's outcome."""

import argparse
import json
from pathlib import Path

from . import shuttle_order as order
from . import shuttle_reaction as ready
from . import shuttle_trials as day
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

TABLES = (("unconfirmed", "signal"), ("published", "signal"), ("published", "hostile"))


def bind(files):
    files["shuttle_decision.mjs"] = (HERE / "shuttle_decision.mjs").read_bytes()
    ready.install(
        files,
        "shuttle_dock.mjs",
        [
            (
                "import { faces }",
                "import { sharedList,chooseReturn } from './shuttle_decision.mjs';\nimport { faces }",
            ),
            (
                "    line = order();",
                """    const view=sharedList(h.situation.tracker,b().reveal(),order().find(u=>u.id===G));
    const choice=chooseReturn(view);
    entry.notice={at:clock(),view,choice};
    if(choice==='hold')return;
    line = order();""",
            ),
        ],
    )


def inputs(views):
    for mode, native, jobs in order.inputs(views):
        active = set()
        items = []
        for q in jobs:
            seed = q["world"]["seed"]
            if seed in active:
                continue
            active.add(seed)
            for table, arm in TABLES:
                j = day.request(q, "secure")
                info = j["world"]["situation"]
                del info["guardTest"]
                info.update(cue=arm, tracker=table)
                items.append(j)
        yield mode, native, items


def plan():
    return {
        "rankEligible": False,
        "prior": order.plan(),
        "tables": [list(x) for x in TABLES],
        "source": {
            k: sha((HERE / k).read_bytes())
            for k in ("shuttle_decision.mjs", "shuttle_policy.py")
        },
    }


def run(first, cue, check, path, workers):
    require(
        not path.is_relative_to(ROOT)
        and not any(path.is_relative_to(v) for v in (first, cue, check))
        and not (path / "complete.json").exists(),
        "external fresh target required",
    )
    a, uids = order.confirm.packages(cue)
    require(a == digest(ready.label(False)), "wrong cue study")
    views = order.controls(first, check)
    path.mkdir(exist_ok=True, parents=True)
    label = plan()
    if not (path / "plan.json").exists():
        write(path / "plan.json", encode(label))
    require((path / "plan.json").read_bytes() == encode(label), "changed decision")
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
        for i in range(0, len(jobs), 48):
            batch = jobs[i : i + 48]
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
                "unexpected decisions",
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
