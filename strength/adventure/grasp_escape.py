"""An alternate adjacent square and a local no-teleport movement probe."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import grasp_reserve as ready
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

NEW = ("grasp_foot.mjs",)
EDITS = ("vigil_relay.mjs",)


def build(src, out, uid, native):
    _, parent = ready.timing.build(src, out, uid, native)
    files = {k: (parent / k).read_bytes() for k in verify_bundle(parent, parent.name)}
    files["grasp_foot.mjs"] = (HERE / "grasp_foot.mjs").read_bytes()
    install(
        files,
        "vigil_relay.mjs",
        [
            (
                "import assert",
                "import {retreat as byFoot} from './grasp_foot.mjs';\nimport assert",
            ),
            (
                "  const responseWindow=",
                "  const foot=byFoot(h,access,W,events,()=>local);\n  const responseWindow=",
            ),
            (
                "const points = inside ? places[to].slice(0,list.length) :",
                """const points = inside ? (h.situation.grasp.alternative==='west'&&to===pile?
          [places[pile][0],[145,110,0]]:places[to].slice(0,list.length)) :""",
            ),
            (
                "      if(departed){",
                """      if(departed&&id===W){
        const pace=foot.choose(v);
        if(pace||foot.active())return pace;
      }
      if(departed){""",
            ),
            (
                "        if (back) return 'returned';",
                """        if(foot.active())return 'foot-stop';
        if (back) return 'returned';""",
            ),
            (
                "adapters:[...responseWindow.adapters,",
                "adapters:[...foot.adapters,...responseWindow.adapters,",
            ),
        ],
    )
    return parent.name, seal(out, files)


def schedule():
    for m, side, uid, native, cases in ready.schedule():
        jobs = []
        for arm, role, team, code, q in cases:
            if code != "prepare" or (team == "guard" and role != "Ref"):
                continue
            for motion in ("west", "foot"):
                trial = deepcopy(q)
                trial["world"]["situation"]["grasp"]["alternative"] = motion
                jobs.append((arm, role, team, motion, trial))
        yield m, side, uid, native, jobs


def protocol():
    return {
        "parent": ready.protocol(),
        "code": {k: sha((HERE / k).read_bytes()) for k in (*NEW, "grasp_escape.py")},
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
        parent, program = build(src, out, uid, native)
        pairs = []
        for i in range(0, len(cases), 60):
            jobs = [x[-1] for x in cases[i : i + 60]]
            dest = out / f"{program.name}-{i}.json"
            if not dest.exists():
                rows = ready.ordinary.shared.main.parent.transport.jobs(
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
