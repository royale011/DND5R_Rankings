"""The scout must actually visit the anchor and bring the bearings back."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import wing_measure as mark
from . import wing_muster as roster
from . import wing_trials as bard
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

STRIDE = 40


def schedule():
    for m, uid, native, rows in roster.schedule():
        group = []
        for role, arm, q in rows:
            if arm not in ("survey", "quiet"):
                continue
            for skip in range(
                2 if q["world"]["seed"] == 316412004 and arm == "survey" else 1
            ):
                req = deepcopy(q)
                sit = req["world"]["situation"]
                sit["wing"]["skip"] = bool(skip)
                sit["grasp"].update(guard=role != roster.staff.AU, style="usual")
                group.append((role, "missing" if skip else arm, req))
        yield m, uid, native, group


def protocol():
    return {
        "base": digest(roster.protocol()),
        "edits": {
            k: sha((HERE / k).read_bytes())
            for k in (*mark.NEW, "wing_measure.py", "wing_transfer.py")
        },
    }


def run(src, out, workers):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not (out / "complete.json").exists(),
        "external work",
    )
    out.mkdir(exist_ok=True, parents=True)
    spec = protocol()
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(spec))
    require((out / "plan.json").read_bytes() == encode(spec), "changed plan")
    info, parents = json.loads((src / "complete.json").read_bytes())
    require(info == digest(roster.protocol()), "parent")
    heads = []
    for (m, old, native, cases), header in zip(schedule(), parents, strict=True):
        require(header[:3] == [m, old, native], "party drift")
        joined, base = header[3:5]
        clone(src, out, joined)
        engine = mark.build(src / base, out)
        stamps = []
        for i in range(0, len(cases), STRIDE):
            jobs = [q for _, _, q in cases[i : i + STRIDE]]
            dest = out / f"{engine.name}-{i}.json"
            if not dest.exists():
                replies = bard.jobs(engine, jobs, workers)
                write(dest, encode([digest(jobs), digest(replies), replies]))
            a, b, rows = json.loads(dest.read_bytes())
            require(
                a == digest(jobs) and b == digest(rows) and len(rows) == len(jobs),
                "lost sample",
            )
            stamps.append([a, b])
            print(m, i + len(rows), len(cases), flush=True)
        verify_bundle(engine, engine.name)
        heads.append([m, old, native, joined, base, engine.name, stamps])
    write(out / "complete.json", encode([digest(spec), heads]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    run(args.source.resolve(), args.out.resolve(), args.workers)
