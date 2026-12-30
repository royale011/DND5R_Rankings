"""Independent openings for the same unassisted Druid. Never count these in the roster."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import lookout_reach as edition
from . import lookout_trials as watch
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .treasury_transport import jobs
from .validation import digest, encode, verify_bundle

STARTS = (336412001, 346412001)
STRIDE = 32


def schedule():
    for m, uid, native, group in watch.schedule():
        template = next(
            q
            for role, arm, tag, q in group
            if role == "Druid" and arm == "survey" and tag == "usual"
        )
        cases = []
        for start in STARTS:
            for seed in range(start, start + 64):
                q = deepcopy(template)
                q["world"]["seed"] = seed
                cases.append(("Druid", "survey", "usual", q))
        yield m, uid, native, cases


def protocol():
    return {
        "calibration": digest(edition.protocol()),
        "starts": STARTS,
        "size": 64,
        "path": sha((HERE / "lookout_holdout.py").read_bytes()),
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
        app = edition.build(src, uid, out)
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
