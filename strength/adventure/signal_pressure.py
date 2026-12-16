"""Check the same legal scout plan under a stricter personal inspection and new openings."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import lookout_holdout as holdout
from . import signal_crew as crew
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .treasury_transport import jobs
from .validation import digest, encode, verify_bundle

STRIDE = 40
NEW = crew.NEW
EDITS = crew.EDITS
build = crew.build


def schedule():
    for m, uid, native, rows in crew.schedule():
        group = []
        for role, name, arm, q in rows:
            if role not in ("Druid", crew.staff.MOON):
                continue
            job = deepcopy(q)
            job["world"]["situation"]["lookout"]["infer"] = "positive"
            group.append((role, name, "search", job))
        template = next(x[-1] for x in rows if x[:2] == ("Druid", "plain"))
        for start in holdout.STARTS:
            for seed in range(start, start + 64):
                q = deepcopy(template)
                q["world"]["seed"] = seed
                group.append(("Druid", "plain", "holdout", q))
        yield m, uid, native, group


def protocol():
    return {
        "parent": digest(crew.protocol()),
        "script": sha((HERE / "signal_pressure.py").read_bytes()),
        "starts": holdout.STARTS,
    }


def run(src, out, workers):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not (out / "complete.json").exists(),
        "external output required",
    )
    out.mkdir(exist_ok=True, parents=True)
    plan = protocol()
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(plan))
    require((out / "plan.json").read_bytes() == encode(plan), "changed inputs")
    heads = []
    for m, uid, native, group in schedule():
        clone(src, out, native)
        app = build(src, uid, out)
        pins = []
        for i in range(0, len(group), STRIDE):
            q = [x[-1] for x in group[i : i + STRIDE]]
            file = out / f"{app.name}-{i}.json"
            if not file.exists():
                rs = jobs(app, q, workers)
                write(file, encode([digest(q), digest(rs), rs]))
            a, b, r = json.loads(file.read_bytes())
            require(
                a == digest(q) and b == digest(r) and len(r) == len(q), "broken chunk"
            )
            pins.append([a, b])
            print(m, i + len(q), len(group), flush=True)
        verify_bundle(app, app.name)
        heads.append([m, uid, native, app.name, pins])
    write(out / "complete.json", encode([digest(plan), heads]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("src", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    a = parser.parse_args()
    run(a.src.resolve(), a.out.resolve(), a.workers)
