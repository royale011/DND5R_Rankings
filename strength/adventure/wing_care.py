"""Re-run every injured return with equal travel and one declared treatment."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import wing_reserve as reserve
from . import wing_trials as bard
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

STRIDE = 32
NEW = ("wing_mend.mjs",)
EDITS = ("contest_day.mjs", "cove_west_run.mjs")


def build(src, uid, out):
    files = {k: (src / uid / k).read_bytes() for k in verify_bundle(src / uid, uid)}
    files.update({n: (HERE / n).read_bytes() for n in NEW})
    install(
        files,
        "contest_day.mjs",
        [
            (
                "import assert",
                "import {treatment} from './wing_mend.mjs';\nimport assert",
            ),
            (
                "const wingFlight=fieldTrip(h,world,recon);",
                "const wingFlight=fieldTrip(h,world,recon);const wingCare=treatment(h);",
            ),
            ("wingFlight,homeward:", "mend:wingCare.run,wingFlight,homeward:"),
            (
                "adapters: [...wingFlight.adapters",
                "adapters: [...wingCare.adapters,...wingFlight.adapters",
            ),
        ],
    )
    install(
        files,
        "cove_west_run.mjs",
        [
            ("  let retry=null;", "  let retry=null,care=null;"),
            (
                "      const next=afterFirst(s,result,world,policy);",
                """      assert.ok(route.outcome==='back-without-view'&&route.hp>0&&route.hp<route.before.hp);
      care=s.league.mend(s);
      const next=afterFirst(s,result,world,policy);""",
            ),
            (
                "{seed:world.seed,first,route,retry}",
                "{seed:world.seed,first,route,retry,care}",
            ),
        ],
    )
    return seal(out, files)


def schedule():
    for m, uid, native, cases in reserve.schedule():
        eligible = set(json.loads((HERE / "wing_injured.json").read_bytes())[m])
        rows = []
        for seat, _, q in cases:
            if q["world"]["seed"] not in eligible:
                continue
            for name, rank in [("wait", 0), ("first", 1), ("second", 2), ("third", 3)]:
                j = deepcopy(q)
                j["world"]["situation"]["treat"] = rank
                rows.append((seat, name, j))
        require(len(rows) == len(eligible) * 4, "changed opening")
        yield m, uid, native, rows


def protocol():
    return {
        "parent": digest(reserve.protocol()),
        "files": {
            n: sha((HERE / n).read_bytes())
            for n in (*NEW, "wing_care.py", "wing_injured.json")
        },
    }


def run(src, out, workers):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not (out / "complete.json").exists(),
        "new lab",
    )
    out.mkdir(exist_ok=True, parents=True)
    plan = protocol()
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(plan))
    require((out / "plan.json").read_bytes() == encode(plan), "plan")
    prev, heads = json.loads((src / "complete.json").read_bytes())
    require(prev == plan["parent"], "parent")
    result = []
    for (m, uid, native, cases), h in zip(schedule(), heads, strict=True):
        require(h[:3] == [m, uid, native], "different case")
        clone(src, out, h[3])
        engine = build(src, h[-2], out)
        pins = []
        for i in range(0, len(cases), STRIDE):
            jobs = [q for _, _, q in cases[i : i + STRIDE]]
            dest = out / f"{engine.name}-{i}.json"
            if not dest.exists():
                rows = bard.jobs(engine, jobs, workers)
                write(dest, encode([digest(jobs), digest(rows), rows]))
            x, y, rows = json.loads(dest.read_bytes())
            require(
                x == digest(jobs) and y == digest(rows) and len(rows) == len(jobs),
                "missing payment",
            )
            pins.append([x, y])
            print(m, i + len(rows), len(cases), flush=True)
        verify_bundle(engine, engine.name)
        result.append([m, uid, native, h[3], h[-2], engine.name, pins])
    write(out / "complete.json", encode([digest(plan), result]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.source.resolve(), a.out.resolve(), a.workers)
