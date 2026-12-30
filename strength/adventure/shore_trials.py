"""A live receipt from the same evacuation may survive the volunteer's collapse."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import backup_consent as study
from . import backup_handoff as earlier
from . import backup_signal as branch
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PILOT = (12104072, 89251147, 12104012, 12104038, 89251211, 12104004, 12104007, 95870060)
PRIORITIES = ("first", "awake")


def groups(pilot=False):
    for mode, base, native, jobs in study.groups():
        queries = []
        for option in PRIORITIES:
            for q in jobs:
                if pilot and q["world"]["seed"] not in PILOT:
                    continue
                ask = deepcopy(q)
                ask["world"]["situation"]["priority"] = option
                queries.append(ask)
        require(
            len(queries) == (2 * len(PILOT) if pilot else 640), "missing paired roster"
        )
        yield mode, base, native, queries


def apply(files):
    earlier.bind(files)
    files["shore_aid.mjs"] = (HERE / "shore_aid.mjs").read_bytes()
    install(
        files,
        "split_return.mjs",
        [
            (
                "import { dispatch as decide }",
                "import {retainedConsent} from './shore_aid.mjs';\nimport { dispatch as decide }",
            ),
            (
                "  const volunteers=[];",
                """  const volunteers=[],permits=[];
  const signed=w=>permits.find(p=>p.who===w&&p.to===cabin.second.join(',')&&p.caster===mission.id);
  const retained=w=>retainedConsent({who:w,casterId:mission.id,to:cabin.second.join(','),prior:permits,
    dead:!!patient(w).actor.dead,awake:!!patient(w).hp});""",
            ),
            (
                "return volunteers.find(v=>meet(v)&&h.load(v)<=h.strength(v)*15)??null;",
                """const eligible=volunteers.filter(v=>meet(v)&&h.load(v)<=h.strength(v)*15);
    if(h.situation.priority==='awake')return eligible.find(v=>patient(v).hp)??eligible[0]??null;
    return eligible[0]??null;""",
            ),
            (
                "      !!v.hp &&\n      !!u.hp &&",
                "      retained(w) &&\n      !!u.hp &&",
            ),
            (
                "      b().eyes(v, u) &&",
                "      (v.hp ? b().eyes(v,u) : !!signed(w)) &&",
            ),
            (
                "      willing = ctx.actorId; volunteers.push(willing);",
                """      willing = ctx.actorId;
      assert.ok(patient(willing).hp && mission.id==='wizard' && !patient(willing).actor.dead);
      permits.push({at:clock(),who:willing,caster:mission.id,to:cabin.second.join(','),action:ctx.actionId,episode:mission.decided});
      volunteers.push(willing);""",
            ),
            (
                "        b().leave(v.ids);",
                """        if (v.ids.length===2) {
          const id=v.ids[1],grant=signed(id);
          assert.ok(grant&&grant.episode===mission.decided&&grant.at<=clock());
          access.shore.arrive(id,grant,ctx.actionId);
        }
        b().leave(v.ids,v.ids.length===2?signed(v.ids[1]):null);""",
            ),
            (
                "    report: () => structuredClone({ plan,",
                "    permits:()=>structuredClone(permits),\n    report: () => structuredClone({ plan,",
            ),
        ],
    )
    install(
        files,
        "contest_rounds.mjs",
        [
            ("function leave(ids) {", "function leave(ids,grant=null) {"),
            (
                "u?.pc && u.hp && !u.escaped && !attached(u).length",
                "u?.pc && !u.actor.dead && (u.hp || (grant && grant.who===id && grant.caster===ids[0] && id===ids[1])) && !u.escaped && !attached(u).length",
            ),
        ],
    )
    install(
        files,
        "contest_day.mjs",
        [
            (
                "import {watch}",
                "import {bindCare} from './shore_aid.mjs';\nimport {watch}",
            ),
            (
                "  const relief=bindReturn(h,rally,{step,",
                """  const shore=bindCare(h,{step,world,current:()=>battle,rally});
  const relief=bindReturn(h,rally,{step,shore,""",
            ),
            (
                "      if (won(b.foes)) {\n        checkpoint",
                "      shore.tick(s);\n      if (won(b.foes)) {\n        checkpoint",
            ),
            ("report,rally,relief,observer:", "report,rally,relief,shore,observer:"),
            (
                "adapters: [...relief.adapters,succession",
                "adapters: [...shore.adapters,...relief.adapters,succession",
            ),
        ],
    )
    install(
        files,
        "split_rally.mjs",
        [
            (
                "    arrived,\n    dispatch,",
                "    arrived,\n    refresh:()=>{if(!trips.length)due=clock()+6;},\n    dispatch,",
            )
        ],
    )
    install(
        files,
        "storm_cove_policy.mjs",
        [
            (
                "    if(s.league.rally.settle(s))return end();",
                "    s.league.shore.finish(s);\n    if(s.league.rally.settle(s))return end();",
            )
        ],
    )
    install(
        files,
        "harbor_check.mjs",
        [
            (
                "if(e.adapterId==='split-transfer'){",
                """if(e.adapterId==='shore-pass'){
           assert.ok(hold===e.declaration.from&&e.actorId===c.holder&&c.at==='cove'&&e.before[hold].state.hp===0);
         }else if(e.adapterId==='split-transfer'){""",
            )
        ],
    )
    install(
        files,
        "contest_observer.mjs",
        [
            (
                "    gestures:actions",
                """    shore:{...game.league.shore.snapshot(),priority:world.situation.priority,
      permits:game.league.relief.permits(),receipts:end.filter(e=>['shore-aid','shore-pass'].includes(e.adapterId)).map(e=>
          [e.at,e.actorId,e.adapterId,e.actionId,e.channel,e.changes.map(c=>[c.id,c.from,c.at,c.oldHolder,c.holder])])},
    gestures:actions""",
            )
        ],
    )


def plan(pilot=False):
    return {
        "pilot": pilot,
        "rankEligible": False,
        "rules": earlier.label(),
        "changes": {
            f: sha((HERE / f).read_bytes())
            for f in ("shore_trials.py", "shore_aid.mjs")
        },
        "samples": [digest(q) for *_, q in groups(pilot)],
    }


def run(root, path, workers, pilot):
    require(
        not path.is_relative_to(ROOT)
        and not path.is_relative_to(root)
        and not (path / "complete.json").exists(),
        "external workspace required",
    )
    path.mkdir(parents=True, exist_ok=True)
    label = plan(pilot)
    if not (path / "plan.json").exists():
        write(path / "plan.json", encode(label))
    require((path / "plan.json").read_bytes() == encode(label), "changed consent plan")
    records = []
    for mode, base, native, jobs in groups(pilot):
        verify_bundle(root / base, base)
        branch.clone(root, path, native)
        body = branch.trials.first.parent.reach_edition.load(root / base)
        apply(body)
        prog = branch.seal(path, body)
        pins = []
        for i in range(0, len(jobs), 64):
            batch = jobs[i : i + 64]
            file = path / f"{prog.name}-{i}.json"
            if not file.exists():
                data = branch.trials.first.driver.jobs(
                    [
                        *branch.trials.first.driver.NODE,
                        str(prog / "contest_observer.mjs"),
                    ],
                    batch,
                    workers,
                    1,
                )
                write(file, encode([digest(batch), digest(data), data]))
            q, pin, rows = json.loads(file.read_bytes())
            require(
                q == digest(batch) and pin == digest(rows) and len(rows) == len(batch),
                "unmatched response",
            )
            pins.append(pin)
            print(
                mode,
                i + len(rows),
                sum(r["shore"]["trip"] is not None for r in rows),
                flush=True,
            )
        records.append([mode, prog.name, pins])
    write(path / "complete.json", encode([digest(label), records]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("original", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    a = p.parse_args()
    run(a.original.resolve(), a.dest.resolve(), a.workers, a.pilot)
