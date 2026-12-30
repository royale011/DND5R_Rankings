"""Matched 2A. First legal in-initiative preventive action, including expended turns."""

import argparse
import json
from itertools import product
from pathlib import Path

from strength.physical_workers import Job, run_jobs

from . import aftermath_edition as native
from . import draw_edition as aligned
from . import draw_trials as draws
from . import street_return
from .cove_eye_edition import install
from .field_profiles import require
from .grid_policy import MODES
from .live_pilot import HERE, ROOT, sha
from .validation import digest, encode, verify_bundle

PLANS = {"cautious": "fallBack", "regular": "aid", "bold": "forward"}
STOCK = ("party", "residents", "without")
STARTS = (
    ("calibration", 21146101, 8),
    ("first", 57125001, 16),
    ("second", 58941001, 16),
)
PINS = {
    "5etools-src": "3661289f26a3cbb6d51fcbdd463eba50c8368dc9cdcc3fe3b55b6dea0e15a044",
    "5etools-cn": "84999f32896f9fe8ccf91dd376d11f29e55d5bd68cc31515ccf73f0d92f40f84",
}


def source():
    for d, p in PINS.items():
        spell = json.loads((ROOT / d / "data/spells/spells-xphb.json").read_bytes())[
            "spell"
        ][1]
        require(
            digest(spell) == p
            and spell.get("ENG_name", spell["name"]) == "Aid"
            and spell["level"] == 2
            and spell["range"]["distance"]["amount"] == 30
            and spell["duration"][0]["duration"] == {"type": "hour", "amount": 8},
            "different Aid",
        )
    return "5etools-src/data/spells/spells-xphb.json#/spell/1"


def build(base, order):
    require(order in STOCK, "unknown priority")
    data = native.files(base)
    name = "adventure/giants-binding.json"
    binding = json.loads(data[name])
    ref = source()
    spell = json.loads((ROOT / ref.split("#")[0]).read_bytes())["spell"][1]
    binding["refs"]["Aid"] = {"ref": ref, "sha256": digest(spell)}
    binding["spells"]["Aid"] = {
        "range": 30,
        "level": 2,
        "components": spell["components"],
        "sourceRef": ref,
    }
    data[name] = encode(binding)
    native.add(data, "frontier_aid.mjs")
    target = "adventure/giants_turns.mjs"
    data[target] = b"import {bindAid} from './frontier_aid.mjs';\n" + data[target]
    install(
        data,
        target,
        [
            (
                "const aid=townCare(",
                """const tryAid=bindAid({order:'"""
                + order
                + """',data,byId,own,range,offer:spellReady,cast,now:clock,
    clear:(pc,r)=>visible(pc,r)&&structureSight(pc,r)==='clear'});
 const aid=townCare(""",
            ),
            (
                "if(v.order.report!==false)reportOrigin(pc);",
                "if(v.order.report!==false)reportOrigin(pc);\n  if(tryAid(pc,v,choice))return true;",
            ),
            ("a.dead=n>=(target.pc!==undefined?a.p.hp:m.hp)", "a.dead=n>=a.p.hp"),
            ("overflow>=m.hp", "overflow>=a.p.hp"),
            (
                "note({action:'damage',id:target.id,cause,parts:applied,",
                "note({action:'damage',id:target.id,maxHP:a.p.hp,cause,parts:applied,",
            ),
        ],
    )
    # Movement toward a creature must use the exact footprint already used
    # in the offer. Never infer its size from a possibly different attack target.
    install(
        data,
        target,
        [
            (
                "creature:true,point:[...r.xy],distance:range(pc,r)",
                "creature:true,point:[...r.xy],width:r.width,z:r.z??0,distance:range(pc,r)",
            ),
            (
                "move(pc,choice.goal,budget,",
                "move(pc,choice.approach??choice.goal,budget,",
            ),
        ],
    )
    install(
        data,
        "adventure/giants_policy.mjs",
        [
            (
                "goal:target&&target.distance>desired?target.point:v.own.point,",
                """approach:target&&target.distance>desired?
   {id:target.id,xy:target.point,width:target.width,z:target.z,seen:target.distance}:null,
   goal:target&&target.distance>desired?target.point:v.own.point,""",
            )
        ],
    )
    return native.seal(base.parent, data)


def inputs(pilot=False):
    for block, start, n in ([("pilot", 61099001, 1)] if pilot else STARTS):
        for seed, mode, style, version in product(
            range(start, start + n), MODES, PLANS, (*STOCK, "reference")
        ):
            yield {
                "day": "2A",
                "mode": mode,
                "seed": seed,
                "block": block,
                "plan": PLANS[style],
                "control": version == "reference",
                "style": style,
                "priority": version,
                "until": 144,
            }


def script():
    runner = street_return.observer().decode()
    first = "const begin = start(h);"
    old = "'cover-assessed',"
    require(runner.count(first) == 1 and runner.count(old) == 1, "different observer")
    return (
        runner.replace(
            first,
            first + """
  const maxes=()=>h.party.actors.map(m=>m.actor.p.hp);
  const initialHP=maxes();""",
        )
        .replace(old, old + " 'Aid',")
        .replace(
            "    begin,",
            """    begin, initialHP, endHP:maxes(),
    approaches:choiceEvents.filter(e=>e.choice.approach).map(e=>{
      const f=e.choice.approach;
      return [e.at,e.id,...e.view.own.point,f.id,...f.xy,f.width,f.z,f.seen];
    }),
    localVitals:moved.map(u=>[u.id,!!u.stable,u.successes,u.failures,!!u.burning]),
    residentSaves:log.filter(e=>e.action==='npc-death-save'&&e.id.startsWith('civil-'))
        .map(e=>[e.at,e.id,e.face,e.after.hp,e.after.dead,e.after.stable]),
    damageCaps:log.filter(e=>e.action==='damage'&&(roster.includes(e.id)||e.id.startsWith('civil-')))
       .map(e=>[e.at,e.id,e.maxHP,e.before.hp,e.amount,e.after.hp,!!e.after.dead]),
""",
        )
        .encode()
    )


def label(pilot):
    return {
        "rankEligible": False,
        "pilot": pilot,
        "bound": source(),
        "pins": PINS,
        "cases": digest(list(inputs(pilot))),
        "program": sha(script()),
        "code": {
            k: sha((HERE / k).read_bytes())
            for k in (
                "frontier_town.py",
                "frontier_aid.mjs",
                "street_return.py",
                "draw_edition.py",
                "draw_scopes.mjs",
            )
        },
    }


def key(q):
    return q["mode"], q["style"], q["priority"]


def validate(q, x, v):
    require(
        x["edition"] == v and x["input"] == q and x["rankEligible"] is False,
        "mismatched intervention",
    )
    return digest(x)


def play(root, workers, pilot):
    require(not root.is_relative_to(ROOT), "isolated study required")
    work = root / ("pilot" if pilot else "town")
    work.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = label(pilot)
    draws.keep(work / "design.json", encode(info))
    draws.keep(work / "town.mjs", script())
    actors = {}
    for mode, style, control in product(MODES, PLANS, (False, True)):
        parent = street_return.bind(
            aligned.build(root / "bases", "2A", mode, PLANS[style], control)
        )
        for v in (("reference",) if control else STOCK):
            actors[mode, style, v] = build(parent, "party" if control else v)
    draws.keep(work / "actors.json", encode([[*k, p.name] for k, p in actors.items()]))
    index = []
    cases = list(inputs(pilot))
    print(len(cases), digest(info), flush=True)
    for i in range(0, len(cases), 48):
        todo = []
        parts = []
        for q in cases[i : i + 48]:
            file = digest(q)
            p = work / (file + ".json.gz")
            part = work / (file + ".part")
            folder = actors[key(q)]
            parts.append((q, p, part, folder.name))
            if p.exists() or part.exists():
                continue
            request = [{**q, "where": str(part)}]
            todo.append(
                Job(
                    file,
                    [
                        "node",
                        "--v8-pool-size=1",
                        str(work / "town.mjs"),
                        str(folder),
                        "2A",
                        json.dumps(request),
                    ],
                    timeout=240,
                    env={
                        "DRAW_RULE": "separate",
                        "DRAW_CHECK": "clean",
                        "UV_THREADPOOL_SIZE": "1",
                    },
                )
            )
        if todo:
            for r in run_jobs(todo, workers):
                require(
                    r.exitcode == 0 and not r.timed_out and not r.error,
                    r.key + " " + r.stderr.decode(errors="replace")[-1450:],
                )
        for q, p, part, v in parts:
            item = draws.old.load(p if p.exists() else part)
            index.append(validate(q, item, v))
            if not p.exists():
                part.replace(p)
        print("recorded", len(index), flush=True)
    for f in actors.values():
        verify_bundle(f, f.name)
    draws.keep(
        work / "complete.json", encode({"label": digest(info), "records": index})
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    play(a.work.resolve(), a.workers, a.pilot)
