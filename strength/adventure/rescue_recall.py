"""Repeat the opening from turn one. Only a diagnosed death opens a recovery route."""

import argparse
import json
from pathlib import Path

from . import rescue_report as parent
from . import rescue_trials as trial
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha
from .validation import digest

SCENES = ("guard", "sentence")
PLANS = ("regular", "keep", "later")
CASES = ("intervention", "wish", "combined", "refusal")


def source():
    out = {}
    for prefix, di in [
        ("src", "81475432e6f87cfffaf98869c590aadaf01f4d8d12fd40c5d6b2a0e43f4a8c3d"),
        ("cn", "844ddb740b507890bda6b776421a6eaf257dab6134d46354e370ed9a25d396df"),
    ]:
        data = ROOT / f"5etools-{prefix}/data"
        record = json.loads((data / "class/class-cleric.json").read_bytes())[
            "classFeature"
        ][39]
        death = json.loads((data / "variantrules.json").read_bytes())["variantrule"][50]
        require(
            digest(record) == di
            and record["level"] == 10
            and death.get("ENG_name", death["name"]) == "Dead"
            and death["source"] == "XPHB",
            "changed mortality",
        )
        out[prefix] = [di, digest(death)]
    dragon = json.loads(
        (ROOT / "5etools-src/data/bestiary/bestiary-wow.json").read_bytes()
    )["monster"][37]
    require(
        dragon["type"] == "dragon"
        and digest(dragon)
        == "c6a057a577acc160bae19cff37450fade5c5cb957eb4f746ad9456b0d0af33ad",
        "ineligible casualty",
    )
    out["dragon"] = digest(dragon)
    return out


def extend(base):
    body = trial.build.earlier.native.files(base)
    trial.build.earlier.native.add(body, "rescue_life.mjs")
    k = "adventure/icecrown_npcs.mjs"
    install(
        body,
        k,
        [
            ("function life(log){", "function life(log,clock){let died=null,ordeal=0;"),
            ("Object.assign(life(log),", "Object.assign(life(log,party.clock),"),
            (
                "hp=value;if(!hp)dead=true;",
                """hp=value;if(!hp&&!dead){dead=true;died=clock();}""",
            ),
            (
                "},get bonds(){return bonds;}",
                """},get died(){return died;},get ordeal(){return ordeal;},
        revive(n,penalty){
          need(dead&&died!==null&&clock()>=died&&!hp&&bonds==='bound','not this casualty');
          dead=false;ordeal=penalty;this.hp=n;
        },get bonds(){return bonds;}""",
            ),
            (
                "continuation?.install({arrangement:",
                "continuation?.install({clock:party.clock,arrangement:",
            ),
            (
                "if(route!=='slot'&&!(route==='wish'&&spell==='Heal'&&rank===6&&id==='Wizard'))",
                """if(route!=='slot'&&!(route==='wish'&&id==='Wizard'&&
       ((spell==='Heal'&&rank===6)||(spell==='Resurrection'&&rank===7)))&&
       !(route==='intervention'&&id==='Cleric'&&spell==='Revivify'&&rank===3))""",
            ),
            (
                "spell:q.t.cost.route==='wish'?'Wish':q.t.cost.spell,",
                "spell:q.t.cost.spell==='Resurrection'?'Wish (Resurrection)':q.t.cost.route==='wish'?'Wish':q.t.cost.spell,",
            ),
            ("rank:q.t.cost.slotRank,effect:", "rank:q.t.cost.slotRank??0,effect:"),
            ("face+15>=e.m.ac", "face+15-dragon.ordeal>=e.m.ac"),
            (
                "log('Rend',{id:e.id,face,damage,action,reach});",
                "log('Rend',{id:e.id,face,damage,action,reach,penalty:dragon.ordeal,ac:e.m.ac+(e.shield?5:0)});",
            ),
        ],
    )
    k = "adventure/icecrown_finish_policy.mjs"
    body[k] = b"import {recall} from './rescue_life.mjs';\n" + body[k]
    install(
        body,
        k,
        [
            (
                "const rescue=watch(api,D,L,ids);",
                "const relief=recall(api,D,L,ids);const rescue=watch(api,D,L,ids);",
            ),
            (
                "const ready=roomCleared()&&rescued()",
                "if(relief.help(id,ctx,dodge))return;const ready=roomCleared()&&rescued()",
            ),
            (
                "let passed=face!==null&&face+mod>=dc",
                "let passed=face!==null&&face+mod-(id===D?dragon.ordeal:0)>=dc",
            ),
            (
                "log('save',{id,by,action,dc,ability,face,mod,passed,legendaryResistance:spent});",
                "log('save',{id,by,action,dc,ability,face,mod,passed,legendaryResistance:spent,penalty:id===D?dragon.ordeal:0});",
            ),
        ],
    )
    return trial.build.earlier.native.seal(base.parent, body)


def build(where):
    return {k: extend(p) for k, p in trial.build.build(where).items()}


def scripts():
    files = trial.scripts()
    key = "aftermath_crown_probe.mjs"
    tag = b"'dragon-damage',"
    require(files[key].count(tag) == 1, "old trace")
    files[key] = files[key].replace(
        tag, tag + b"'approach-body','return-attempt','save',"
    )
    return files


def inputs(scene, pilot=False):
    require(scene in SCENES, "unregistered exposure")
    for q in trial.schedule(scene):
        if q["policy"] not in PLANS or (
            pilot and q["seed"] not in (76001801, 76001809, 76001832)
        ):
            continue
        for option in CASES:
            if q["control"] and option in ("intervention", "combined"):
                continue
            request = {
                **q["request"],
                "recovery": ("combined" if option == "refusal" else option),
                "acceptReturn": option != "refusal",
            }
            yield {**q, "recovery": option, "request": request}


def label(scene, pilot):
    return {
        "rankEligible": False,
        "scene": scene,
        "pilot": pilot,
        "conditions": digest(list(inputs(scene, pilot))),
        "sources": source(),
        "spells": trial.build.sources(),
        "scripts": {n: sha(b) for n, b in scripts().items()},
        "base": sha((parent.folder(scene) / "summary.json").read_bytes()),
        "modules": {
            n: sha((HERE / n).read_bytes())
            for n in [
                "rescue_recall.py",
                "rescue_life.mjs",
                "rescue_edition.py",
                "rescue_trials.py",
                "frontier_confirm.py",
            ]
        },
    }


def play(folder, scene, workers, pilot):
    trial.runner.execute(
        folder,
        workers,
        "4A",
        label(scene, pilot),
        scripts(),
        build,
        lambda: inputs(scene, pilot),
        trial.address,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("scene", choices=SCENES)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    a = p.parse_args()
    play(a.folder.resolve(), a.scene, a.workers, a.pilot)
