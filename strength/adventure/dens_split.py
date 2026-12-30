"""Freeze one visible coordination rule, then test two further waves from the start."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import dens_repair as repair
from . import dens_trials as lanes
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

ARMS = ("stay", "separate", "confirmed")
STARTS = (416412001, 426412001)
NEW = ("dens_choice.mjs",)
EDITS = ("perch_day.mjs", "vigil_relay.mjs", "cove_west_run.mjs")


def build(src, out, uid, native):
    clone(src, out, native)
    files = {n: (src / uid / n).read_bytes() for n in verify_bundle(src / uid, uid)}
    files["dens_choice.mjs"] = (HERE / "dens_choice.mjs").read_bytes()
    install(
        files,
        "vigil_relay.mjs",
        [
            (
                "import assert",
                "import {depart,signal} from './dens_choice.mjs';\nimport assert",
            ),
            (
                "  const unit = (id) => b().by(id);",
                "  let division=null;const unit = (id) => b().by(id);",
            ),
            (
                "        if(pace||foot.active())return pace;",
                """        if(pace&&!division){
          const known=signal(b(),unit(W),unit(B));
          division={at:clock(),n:b().round,observed:known,leave:depart(h.situation.divide,known)};
        }
        if(division?.leave&&(pace||foot.active()))return pace;""",
            ),
            (
                "{ ready, departed, back, collision, events }",
                "{ ready, departed, back, collision, events, division }",
            ),
        ],
    )
    day = (HERE / "perch_day.mjs").read_text()
    finish = day[day.index("  aid = s.league.coast.resolve(s);") :].replace(
        "s.league.coast.resolve(s);", "s.league.coast.resolve(s,()=>{});"
    )
    old = files["perch_day.mjs"].decode()
    files["perch_day.mjs"] = (
        old[: old.index("  assert.equal(pos(second).holder,null);")]
        + """  if(pos(second).holder===null)return nextPhase(s,structuredClone(output('departed')));
"""
        + finish
    ).encode()
    install(
        files,
        "cove_west_run.mjs",
        [
            (
                "  const next=afterFirst(s,result,world,policy);",
                """  if(first.stop!=='returned'){
    console.log(JSON.stringify({prior:{seed:world.seed,label,...first},after:null}));continue;
  }
  const next=afterFirst(s,result,world,policy);""",
            ),
            (
                "  console.log(JSON.stringify(complete(s,prefix,world.situation)));",
                """  console.log(JSON.stringify(['hand-contact','entry-contact','guide-contact'].includes(last.stage)?
     complete(s,prefix,world.situation):{prior:prefix,after:null}));""",
            ),
        ],
    )
    return seal(out, files)


def schedule():
    for m, side, uid, native, cases in lanes.old.schedule():
        if not side:
            continue
        jobs = []
        for start in STARTS:
            for seed in range(start, start + 32):
                for role, team in [("Barbarian", "guest"), ("Ref", "guard")]:
                    template = next(
                        q
                        for _, r, t, d, q in cases
                        if role == r and team == t and d == "foot"
                    )
                    for arm in ARMS:
                        request = deepcopy(template)
                        request["world"]["seed"] = seed
                        request["world"]["situation"].update(
                            divide=arm, dens=lanes.DEFAULT.copy()
                        )
                        jobs.append((role, arm, request))
        ledger = json.loads((lanes.ORIGIN / "inputs.json").read_bytes())["heads"][
            "escape"
        ]
        program = next(h[3] for h in ledger if h[0] == m and h[1])
        yield m, program, native, jobs


def protocol():
    return {
        "source": {
            n: sha((HERE / n).read_bytes())
            for n in (*NEW, "dens_split.py", "perch_day.mjs")
        },
        "initial": lanes.protocol(),
        "waves": STARTS,
        "plans": ARMS,
    }


def run(src, out, workers):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not (out / "complete.json").exists(),
        "new workspace",
    )
    out.mkdir(exist_ok=True, parents=True)
    spec = protocol()
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(spec))
    require(encode(spec) == (out / "plan.json").read_bytes(), "previous plan")
    tag, parents = json.loads((src / "complete.json").read_bytes())
    require(tag == digest(lanes.protocol()), "parent walk")
    heads = []
    for m, uid, native, cases in schedule():
        parent = next(t[3] for t in parents if t[:3] == [m, True, uid])
        program = build(src, out, parent, native)
        pins = []
        for i in range(0, len(cases), 48):
            jobs = [q for _, _, q in cases[i : i + 48]]
            dest = out / f"{program.name}-{i}.json"
            if not dest.exists():
                rows = repair.edge.io.jobs(program, jobs, workers)
                write(dest, encode([digest(jobs), digest(rows), rows]))
            a, b, rows = json.loads(dest.read_bytes())
            require(
                len(jobs) == len(rows) and digest(jobs) == a and digest(rows) == b,
                "unequal counts",
            )
            pins.append([a, b])
            print(m, i + len(rows), len(cases), flush=True)
        verify_bundle(program, program.name)
        heads.append([m, parent, program.name, pins])
    write(out / "complete.json", encode([digest(spec), heads]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.source.resolve(), a.out.resolve(), a.workers)
