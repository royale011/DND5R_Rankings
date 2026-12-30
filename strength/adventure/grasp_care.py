"""A single additional decision after a paid heal and a declared deferral.
All variants wait one turn. Admission is by prior state, before treatment."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import grasp_field as field
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

NEW = ()
EDITS = ("vigil_sequence.mjs", "vigil_relay.mjs")
OPENINGS = HERE / "grasp_waiting.json"


def build(src, out, uid, native):
    _, parent = field.build(src, out, uid, native)
    files = {k: (parent / k).read_bytes() for k in verify_bundle(parent, parent.name)}
    install(
        files,
        "vigil_relay.mjs",
        [
            ("  let used=false;", "  let used=0;"),
            (
                "if(id!==B||used||ready||!defender.location()",
                "if(id!==B||used>=2||ready||!defender.location()",
            ),
            (
                "if(m.actor.hp*2>m.actor.p.hp)return [];",
                "if(used===0&&m.actor.hp*2>m.actor.p.hp)return [];",
            ),
            (
                "assert.ok(!used&&amount>0&&before+amount===a.hp);",
                "assert.ok(used<2&&amount>0&&before+amount===a.hp);",
            ),
            ("used=true;a.bonus=false;", "used++;a.bonus=false;"),
        ],
    )
    install(
        files,
        "vigil_sequence.mjs",
        [
            (
                "  if(!advice[style])return out('defer');",
                """  assert.ok(style==='usual'&&!advice.usual&&advice.urgent);
  tick();
  const mode=v.field.care;
  if(mode!=='wait'){
    assert.ok(v.eligible()&&s.session.nextOwnTurnAt(B)<=s.session.now);
    s.sceneTurn(B,t=>t.attempts.find(q=>q.adapterId==='vigil-heal'));
    assert.ok(pilot.hp>facts.pilot);
  }
  const revised={...facts,pilot:pilot.hp,time:first.prior.night-s.session.now,canPay:v.completeRoute(B)};
  const decision=decide(revised);
  briefing.recheck={at:s.session.now,mode,facts:revised,advice:decision,state:v.state()};
  if(!decision[mode==='assess'?'usual':'urgent'])return out('defer');""",
            )
        ],
    )
    return parent.name, seal(out, files)


def schedule():
    opened = json.loads(OPENINGS.read_bytes())
    for m, side, uid, native, cases in field.schedule():
        jobs = []
        for arm, role, seat, code, q in cases:
            if code != "reserve" or [m, role, q["world"]["seed"]] not in opened:
                continue
            for act in ("wait", "treat", "assess"):
                j = deepcopy(q)
                j["world"]["situation"]["grasp"]["care"] = act
                jobs.append((arm, role, seat, act, j))
        yield m, side, uid, native, jobs


def protocol():
    return {
        "parent": field.protocol(),
        "code": sha((HERE / "grasp_care.py").read_bytes()),
        "eligible": sha(OPENINGS.read_bytes()),
    }


def eligible(src):
    keys = []
    for m, side, _, uid, pins in json.loads((src / "complete.json").read_bytes())[1]:
        for i, hashes in enumerate(pins):
            a, b, rows = json.loads((src / f"{uid}-{60*i}.json").read_bytes())
            require([a, b] == hashes and digest(rows) == b, "wrong field evidence")
            for r in rows:
                if "first" not in r or r["after"]["stage"] != "defer":
                    continue
                x = r["after"]["briefing"]
                require(
                    x["style"] == "usual"
                    and not x["advice"]["usual"]
                    and x["advice"]["urgent"],
                    "post-outcome selection",
                )
                p = r["first"]["prior"]
                keys.append([m, p["initial"]["roster"][0], p["seed"]])
    return sorted(keys)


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
                rows = field.base.shared.main.parent.transport.jobs(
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
