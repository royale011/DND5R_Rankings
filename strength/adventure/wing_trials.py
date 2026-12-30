"""B12 scout to B13. Keep each opening with its own costs and perceptions."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import dens_ledger as parent
from . import wing_edition as edition
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .treasury_transport import jobs
from .validation import digest, encode, verify_bundle

PRIOR = parent.PUBLIC
PUBLIC = PRIOR.with_name("wing-20261216")
STRIDE = 36
DEFAULT = {
    "recall": "clear",
    "site": "trail-30",
    "share": True,
    "halt": False,
    "veil": True,
    "casts": 1,
    "wait": 2,
}
PLANS = {
    "observed": ("look", {}),
    "wait": ("look", {"casts": 0}),
    "second": ("look", {"casts": 2}),
    "unseen": ("look", {"recall": "no-recall"}),
    "glance": ("follow", {}),
    "accept": ("follow", {"recall": "glimpse"}),
    "hold": ("look", {"halt": True}),
    "mouth": ("look", {"site": "cove"}),
    "far": ("look", {"site": "trail-65"}),
    "alone": ("look", {"share": False}),
    "visible": ("look", {"veil": False}),
    "careful": ("look", {}),
    "urgent": ("look", {}),
    "station": ("stay", {"recall": "glimpse"}),
}


def schedule():
    info, data = parent.parse(PRIOR, ["return"])
    info["studies"] = {"return": info["studies"]["return"]}
    ids = {v[2] for v in info["studies"]["return"][1]}
    info["programs"] = {k: v for k, v in info["programs"].items() if k in ids}
    replay = iter(parent.unpack(info, data, ["return"]))
    native = iter(parent.home.schedule())
    for m, _, program, stamps in info["studies"]["return"][1]:
        mode, _, base, rows = next(native)
        require(
            m == mode and len(stamps) == (len(rows) + 31) // 32,
            "unexpected scout program",
        )
        cases = []
        grouped = {}
        for seat, arm, q in rows:
            mode, (_, s, _, _, k, seed), check, before, _ = next(replay)
            require(
                mode == m and s == seat and arm == k and q == check,
                "wrong parent scout",
            )
            grouped.setdefault((seat, seed), {})[arm] = (q, before)
        for (role, seed), paths in grouped.items():
            for name, (branch, changes) in PLANS.items():
                q, prior = paths[branch]
                if not prior["retreat"]["seen"] and name != "observed":
                    continue
                job = deepcopy(q)
                s = job["world"]["situation"]
                s["wing"] = {**DEFAULT, **changes}
                s["grasp"]["style"] = name if name in ("urgent", "careful") else "usual"
                require(
                    "packet" not in s
                    and job["policy"]["retrieval"] == "hand"
                    and not job["world"]["survey"],
                    "free map",
                )
                cases.append((role, name, job, prior))
        yield m, program, base, cases
    require(next(replay, None) is None and next(native, None) is None, "lost parent")


def protocol():
    return {
        "sources": {
            n: sha((HERE / n).read_bytes())
            for n in (*edition.NEW, "wing_trials.py", "wing_edition.py")
        },
        "parent": sha((PRIOR / "summary.json").read_bytes()),
        "plans": PLANS,
        "defaults": DEFAULT,
    }


def run(src, out, workers):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not (out / "complete.json").exists(),
        "external work",
    )
    out.mkdir(exist_ok=True, parents=True)
    plan = protocol()
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(plan))
    require(encode(plan) == (out / "plan.json").read_bytes(), "different plan")
    heads = []
    for m, uid, base, cases in schedule():
        engine = edition.build(src, out, uid, base)
        stamps = []
        for i in range(0, len(cases), STRIDE):
            group = cases[i : i + STRIDE]
            requests = [q for _, _, q, _ in group]
            path = out / f"{engine.name}-{i}.json"
            if not path.exists():
                rows = jobs(engine, requests, workers)
                write(path, encode([digest(requests), digest(rows), rows]))
            a, b, rows = json.loads(path.read_bytes())
            require(
                a == digest(requests) and b == digest(rows) and len(group) == len(rows),
                "broken chunk",
            )
            stamps.append([a, b])
            print(m, cases[0][0], i + len(group), len(cases), flush=True)
        verify_bundle(engine, engine.name)
        heads.append([m, uid, engine.name, stamps])
    write(out / "complete.json", encode([digest(plan), heads]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.source.resolve(), a.out.resolve(), a.workers)
