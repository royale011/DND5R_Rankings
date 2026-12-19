"""Keep role assignment, preparation time and target rules independent."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import grasp_timing as timing
from . import grasp_trials as ordinary
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

ARMS = ("pass", "prepare", "prepare-song", "hard", "hard-song", "tie", "tie-song")


def settings(code, guard):
    return {
        "guard": guard,
        "rule": "hard" if code.startswith("hard") else "force",
        "song": "song" in code,
        "tie": "second" if code.startswith("tie") else "pilot",
        "ready": code != "pass",
        "rage": True,
    }


def schedule():
    for m, side, uid, native, rows in ordinary.schedule():
        cases = []
        for arm, role, team, code, q in rows:
            if code != "force" or role == "Alternate":
                continue
            for study in ARMS:
                j = deepcopy(q)
                j["world"]["situation"]["grasp"] = settings(study, team == "guard")
                cases.append((arm, role, team, study, j))
        yield m, side, uid, native, cases


def protocol():
    return {
        "base": ordinary.protocol(),
        "code": {
            n: sha((HERE / n).read_bytes())
            for n in (*timing.NEW, "grasp_timing.py", "grasp_reserve.py")
        },
    }


def execute(src, out, workers):
    require(
        not out.resolve().is_relative_to(ROOT)
        and not out.resolve().is_relative_to(src)
        and not (out / "complete.json").exists(),
        "external output",
    )
    out.mkdir(parents=True, exist_ok=True)
    plan = protocol()
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(plan))
    require((out / "plan.json").read_bytes() == encode(plan), "invalid resume")
    heads = []
    for m, side, uid, native, cases in schedule():
        parent, program = timing.build(src, out, uid, native)
        pairs = []
        for i in range(0, len(cases), 60):
            jobs = [x[-1] for x in cases[i : i + 60]]
            dest = out / f"{program.name}-{i}.json"
            if not dest.exists():
                rows = ordinary.shared.main.parent.transport.jobs(
                    program, jobs, workers
                )
                write(dest, encode([digest(jobs), digest(rows), rows]))
            x, y, data = json.loads(dest.read_bytes())
            require(
                len(data) == len(jobs) and x == digest(jobs) and y == digest(data),
                "mismatched receipt",
            )
            pairs.append([x, y])
            print(m, side, i + len(jobs), len(cases), flush=True)
        verify_bundle(program, program.name)
        heads.append([m, side, parent, program.name, pairs])
    write(out / "complete.json", encode([digest(plan), heads]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    execute(a.source.resolve(), a.out.resolve(), a.workers)
