"""Predeclare pace on the whole cohort, including flights with no previous alarm."""

import argparse
import csv
import json
from copy import deepcopy
from pathlib import Path

from . import lookout_bard as bard
from . import lookout_trials as watch
from . import wing_staff
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .treasury_transport import jobs
from .validation import digest, encode, verify_bundle

STRIDE = 32
EXCLUDE = {"hide-window", "declined", "B6", "B2"}


def plan(n):
    with (watch.PRIOR / "policies.csv").open(encoding="utf-8-sig") as f:
        stages = {
            (r["grid"], r["seat"], r["plan"], int(r["seed"])): r["first"]
            for r in csv.DictReader(f)
            if r["exposed"] == "0" and r["first"] not in EXCLUDE
        }
    if n == "scouts":
        parent = json.loads((watch.PRIOR / "passage.json").read_bytes())[0]
        for (m, _, _, group), h in zip(
            watch.base.source.schedule(), parent["info"][1], strict=True
        ):
            work = []
            for role, arm, q in group:
                k = (m, role, arm, q["world"]["seed"])
                if k not in stages:
                    continue
                status = stages.pop(k)
                # A departure from B12 on foot/wing is only reached if
                # actually on the return leg. A spellcaster jumps instead.
                labels = ["usual", "approach"]
                if status == "reported" and role != wing_staff.AU:
                    labels += ["departure", "pace"]
                for label in labels:
                    job = deepcopy(q)
                    settings = job["world"]["situation"]
                    settings["alarm"] = {"shield": True}
                    settings["bearing"] = watch.base.CONFIG.copy()
                    if role == wing_staff.AU:
                        settings.update(treat=1, news="share")
                    settings["lookout"] = {**watch.NORMAL, **watch.CONDITIONS[label]}
                    work.append((role, arm, label, job))
            require(m == h[1], "unmatched site")
            yield m, h[-2], h[3], work
        require(not stages, "missing non-contact flight")
    else:
        require(n == "companions", "unknown cohort")
        with (bard.wing_trials.PRIOR / "entry.csv").open(encoding="utf-8-sig") as f:
            points = {
                (v["grid"], v["seat"], int(v["seed"]))
                for v in csv.DictReader(f)
                if v["plan"] == "owl" and v["stage"] in ("reverted", "view")
            }
        for m, uid, native, rows in bard.schedule():
            work = []
            for role, arm, label, q in rows:
                k = (m, role, q["world"]["seed"])
                if label != "usual" or k not in points:
                    continue
                points.remove(k)
                job = deepcopy(q)
                job["world"]["situation"]["lookout"]["inside"] = True
                work.append((role, arm, "approach", job))
            yield m, uid, native, work
        require(not points, "unmatched companion")


def contract(name):
    return {
        "source": digest(watch.protocol() if name == "scouts" else bard.protocol()),
        "cohort": name,
        "script": sha((HERE / "lookout_pace.py").read_bytes()),
    }


def prepare(src, out, n):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not (out / "complete.json").exists(),
        "fresh external output",
    )
    out.mkdir(exist_ok=True, parents=True)
    spec = contract(n)
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(spec))
    require((out / "plan.json").read_bytes() == encode(spec), "modified plan")
    for m, uid, native, rows in plan(n):
        clone(src, out, native)
        target = (watch.edition if n == "scouts" else bard).build(src, uid, out)
        yield m, uid, native, target, rows


def run(src, out, name, workers, results=None):
    heads = []
    for m, uid, native, engine, group in prepare(src, out, name):
        pins = []
        for start in range(0, len(group), STRIDE):
            qs = [x[-1] for x in group[start : start + STRIDE]]
            path = out / f"{engine.name}-{start}.json"
            if not path.exists():
                rs = (
                    jobs(engine, qs, workers)
                    if results is None
                    else [next(results) for _ in qs]
                )
                write(path, encode([digest(qs), digest(rs), rs]))
            a, b, replies = json.loads(path.read_bytes())
            require(
                a == digest(qs) and b == digest(replies) and len(replies) == len(qs),
                "corrupt results",
            )
            pins.append([a, b])
            print(name, m, start + len(qs), len(group), flush=True)
        verify_bundle(engine, engine.name)
        heads.append([m, uid, native, engine.name, pins])
    if results is not None:
        require(next(results, None) is None, "unexpected output")
    write(out / "complete.json", encode([digest(contract(name)), heads]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("src", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("name", choices=("scouts", "companions"))
    parser.add_argument("--workers", type=int, default=1)
    a = parser.parse_args()
    run(a.src.resolve(), a.out.resolve(), a.name, a.workers)
