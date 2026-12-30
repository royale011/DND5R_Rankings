"""Select only by a completed prior acquisition, never by return success."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import dens_edition as edition
from . import grasp_escape as old
from . import grasp_ledger as history
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

ORIGIN = history.force.PUBLIC
PUBLIC = ORIGIN.with_name("dens-20261216")
DEFAULT = {
    "pursuit": "live",
    "pace": "safe",
    "sight": "torch",
    "pack": True,
    "fungi": "spores",
    "posts": "working",
}
ARMS = {
    "walk": {},
    "late": {"pack": False},
    "hurry": {"pace": "dash"},
    "close": {"fungi": "close"},
    "glow": {"posts": "light"},
    "exposed": {"posts": "run"},
    "separate": {"pursuit": "separate"},
    "quiet": {"fungi": "off"},
    "dark": {"sight": "none"},
}


def seeds():
    index = json.loads((ORIGIN / "inputs.json").read_bytes())["heads"]["escape"]
    pointers = iter(json.loads((ORIGIN / "escape.json").read_bytes()))
    pool = [json.loads(v) for v in (ORIGIN / "escape.jsonl").read_bytes().splitlines()]
    for (m, ref, _, native, group), (g, side, parent, uid, pins) in zip(
        old.schedule(), index, strict=True
    ):
        require((m, ref) == (g, side), "wrong earlier party")
        picked = []
        for arm, seat, companion, mode, q in group:
            i, j = next(pointers)
            first, z = pool[i], pool[j]
            require(
                q["world"]["seed"] == first["prior"]["seed"]
                and z["grasp"]["rider"]
                == ("cleric" if companion == "guard" else "wizard"),
                "bad identifier",
            )
            if not any(
                e["op"] == "check" and e.get("reaction") and e["passed"]
                for e in z["events"]
            ):
                continue
            picked.append((seat, companion, mode, q, first, z))
        yield m, ref, uid, native, picked
    require(next(pointers, None) is None, "excess openings")


def schedule(arms=ARMS):
    for m, side, uid, native, picked in seeds():
        jobs = []
        for seat, companion, mode, q, f, z in picked:
            for label, changes in arms.items():
                j = deepcopy(q)
                j["world"]["situation"]["dens"] = {**DEFAULT, **changes}
                jobs.append((seat, companion, mode, label, j))
        yield m, side, uid, native, jobs


def protocol():
    return {
        "rankEligible": False,
        "version": sha((ORIGIN / "summary.json").read_bytes()),
        "source": {
            n: sha((HERE / n).read_bytes())
            for n in (*edition.NEW, "dens_trials.py", "dens_edition.py")
        },
    }


def run(src, out, workers, names=None):
    require(
        not out.resolve().is_relative_to(ROOT)
        and not out.resolve().is_relative_to(src)
        and not (out / "complete.json").exists(),
        "new destination",
    )
    out.mkdir(exist_ok=True, parents=True)
    plan = protocol()
    if names:
        plan["sample"] = names
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(plan))
    require((out / "plan.json").read_bytes() == encode(plan), "wrong input")
    headers = []
    for m, side, uid, native, cases in schedule(
        {k: ARMS[k] for k in names} if names else ARMS
    ):
        program = edition.build(src, out, uid, native)
        pins = []
        for i in range(0, len(cases), 30):
            jobs = [x[-1] for x in cases[i : i + 30]]
            p = out / f"{program.name}-{i}.json"
            if not p.exists():
                records = old.ready.ordinary.shared.main.parent.transport.jobs(
                    program, jobs, workers
                )
                write(p, encode([digest(jobs), digest(records), records]))
            a, b, r = json.loads(p.read_bytes())
            require(
                len(r) == len(jobs) and a == digest(jobs) and b == digest(r),
                "incomplete jobs",
            )
            pins.append([a, b])
            print(m, side, i + len(r), len(cases), flush=True)
        verify_bundle(program, program.name)
        headers.append([m, side, uid, program.name, pins])
    write(out / "complete.json", encode([digest(plan), headers]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--sample", nargs="+", choices=list(ARMS))
    a = p.parse_args()
    run(a.source.resolve(), a.out.resolve(), a.workers, a.sample)
