"""Keep the same initiative, actors, inventory and clocks from F1 into F2."""

import argparse
import json
from itertools import product
from pathlib import Path

from . import grid_policy as grid
from . import hall_bounds as base
from . import joined_loadout as kit
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha
from .validation import digest, encode

native = base.parent.native
runner = base.parent.receipt.parent.earlier
BASE = (68492701, 69204101)
FRESH = (71606301, 73308101)
CONFIRM = ("follow", "early", "retreat", "wait", "stride", "fixed-dragon")
OPTIONS = (
    "follow",
    "early",
    "retreat",
    "wait",
    "no-reaction",
    "dash",
    "spend",
    "no-bonus",
    "refused",
    "persist",
    "defend",
    "stride",
    "fixed-dragon",
)


def schedule(pilot=False):
    starts = (68492701, 69204101) if pilot else (*BASE, *FRESH)
    for start in starts:
        arms = OPTIONS if start in BASE else CONFIRM
        for seed, mode, control, variant in product(
            range(start, start + (3 if pilot else 32)), grid.MODES, (False, True), arms
        ):
            clock = {"early": "threshold", "retreat": "arrival"}.get(variant, "room")
            req = base.parent.receipt.parent.trial.instructions("guard", "regular")
            req.update(
                recovery="combined",
                acceptReturn=variant != "refused",
                conserve=False,
                activation=clock,
                sprint=variant != "no-bonus",
                reserve=variant != "spend",
                aim="group",
                passAllies=True,
                pause=variant == "wait",
                react=variant != "no-reaction",
                alwaysDash=variant == "dash",
                humanoid=True,
                persist=variant == "persist",
                blast=variant != "defend",
                blink=variant == "stride",
                mobile=variant != "fixed-dragon",
            )
            yield {
                "day": "4A",
                "seed": seed,
                "mode": mode,
                "control": control,
                "variant": variant,
                "request": req,
            }


def bind(parent, loadout):
    files = native.files(parent)
    native.add(files, "joined_hall.mjs")
    native.add(files, "joined_support.mjs")
    native.add(files, "joined_dragon.mjs")
    geometry = "adventure/icecrown_geometry.mjs"
    files[geometry] = b"import {stride} from './joined_dragon.mjs';\n" + files[geometry]
    packet = json.loads(files["packet.json"])
    prepared = json.loads((loadout / "packet.json").read_bytes())
    require(
        all(
            prepared[k] == packet[k]
            for k in prepared
            if k not in ("sources", "selections", "partyEdition")
        ),
        "different party bridge",
    )
    key = kit.icecrown_edition.PICKS[2]
    require(
        all(
            packet["selections"][n] == v
            for n, v in prepared["selections"].items()
            if n != key
        ),
        "unrelated equipment",
    )
    packet["selections"][key] = prepared["selections"][key]
    packet["partyEdition"] = prepared["partyEdition"]
    packet["sources"] = prepared["sources"] + [
        e for e in packet["sources"] if e not in prepared["sources"]
    ]
    files["packet.json"] = encode(packet)
    levels = "adventure/battle-levels.json"
    rows = json.loads(files[levels])
    rows[key] = json.loads((loadout / levels).read_bytes())[key]
    files[levels] = encode(rows)

    def patch(name, edits):
        install(files, "adventure/" + name + ".mjs", edits)

    policy = "adventure/icecrown_finish_policy.mjs"
    files[policy] = (
        b"import {link} from './joined_hall.mjs';import {support} from './joined_support.mjs';\n"
        + files[policy]
    )
    body = files[policy].decode()

    def section(start, end):
        require(
            body.count(start) == 1 and body.count(end) == 1, "changed event boundary"
        )
        return body[body.index(start) : body.index(end, body.index(start))]

    patch(
        "frontier_walk",
        [
            ("price, debt, left })", "price, debt, left, canStep=()=>true })"),
            ("if (!canPass(p)", "if (!canStep(u.p,p)||!canPass(p)"),
        ],
    )
    patch(
        "icecrown_geometry",
        [
            (
                "contact,walk,zone,pos",
                """canLand:(id,p)=>p.zone===zone(id)&&p.w===1&&free(p,p.zone,id),
          blink(id,p){if(p.zone!==zone(id)||!free(p,p.zone,id))throw Error('blocked');at.set(id,{...p});},contact,walk,zone,pos""",
            ),
            ("const walkAcross=(id,to)=>", "const walkAcross=(id,to,pass=[])=>"),
            (
                "||!doorway(id,p)||to!==real||!free(q,to,id)",
                "||p.y+p.w!==1||to!==real||!free(q,to,id,pass)",
            ),
            (
                "  function pursue(id,pass,left){",
                """  function enterRoom(id,pass,left){
      const start=at.get(id);
      const zoneOf=p=>p.y<1?extra.entry:real;
      return approach({start,goal:p=>p.y>=1,canPass:p=>free(p,zoneOf(p),id,pass),
        canStep:(a,b)=>zoneOf(a)===zoneOf(b)||a.x===b.x&&a.y===0&&b.y===1,
        canStop:p=>free(p,zoneOf(p),id),price:walk.price,debt:walk.initial(id),left});
    }
    function pursue(id,pass,left){""",
            ),
            ("through,pursue,doorway", "through,enterRoom,pursue,doorway"),
            (
                "return {elf(){body[real]=rect(0,11);}",
                """return {standing:id=>free(at.get(id),zone(id),id),stride:stride({walk,body,real,at,retired,dist,D}),
        elf(){const p=body[real];if(p.w===3)body[real]=rect(p.x+1,p.y+1);}""",
            ),
        ],
    )
    patch(
        "aftermath_crown",
        [
            ("let serial = 0, rubble", "let check=()=>true; let serial = 0, rubble"),
            (
                "if (n > left) return false;",
                "if (n > left||!check(id,p,q)) return false;",
            ),
            ("terrain,rubble(fn){", "terrain,interrupt(fn){check=fn;},rubble(fn){"),
        ],
    )
    patch(
        "icecrown_finish_policy",
        [
            (
                "  const foeIds=()=>",
                """  const joined=link(api,{D,S,ids,real,F1,attack,save,moveNpc,across,
      clockRoom:()=>inF2,lose:why=>{failed=why;},
      signal:(cause,id)=>{inF2=true;log('activate',{id,cause,hp:dragon.hp});}});
  const foeIds=()=>""",
            ),
            (
                "  const pcTargets=",
                "  const backupPlan=support(api,attack,foeIds);const pcTargets=",
            ),
            (
                "    if(!ctx.main())return;",
                "    if(!ctx.main())return;if(backupPlan.blast(id,ctx))return;",
            ),
            (
                "    if(e.hp)return;",
                "    if(e.id===S)joined.injury(amount);if(e.hp)return;",
            ),
            ("function across(id){", "function across(id,pass=[],extraFeet=0){"),
            ("space.walkAcross(id,real)", "space.walkAcross(id,real,pass)"),
            ("const feet=5*origin.w;", "const feet=5*origin.w+extraFeet;"),
            (
                "if(id!==S||api.arrangement.options.activation==='threshold')inF2=true;",
                "joined.enter(id);",
            ),
            (
                section(
                    "    if(pursuit&&z(id)===F1&&retreat){",
                    "    if(plan==='none'||dragon.dead",
                ),
                """    if(pursuit&&z(id)===F1&&(retreat||foes.every(f=>unit(f).hp===0))){
      if(joined.heard(id)&&!joined.waiting())backupPlan.blink(id);
      left=joined.advance(id,ctx,left,api.chronicle().at(-1).round);
    }
    left=joined.clearSill(id,left);
""",
            ),
            (
                "function pc(id,ctx){if(entered)return;visage();",
                "function pc(id,ctx){visage();",
            ),
            (
                "const rescue=watch(api,D,L,ids);",
                "const rescue=watch({...api,heard:joined.heard},D,[...L,S],ids);",
            ),
            (
                section(
                    "    if(z(id)===F1&&ids.some(p=>", "    if(z(id)===F1&&retreat){"
                ),
                "    if(joined.rite(retreat))return;\n",
            ),
            (
                "alarm=true;log('alarm',{id,prior,crossed});",
                "alarm=true;log('alarm',{id,prior,crossed});joined.notify();",
            ),
            (
                "if(z(id)===real&&!entered&&api.arrangement.options.activation==='room')return;",
                "if(z(id)===real&&!entered&&!inF2&&api.arrangement.options.activation==='room')return;",
            ),
            ("if(!inF2||failed||entered)return;", "if(!inF2||failed)return;"),
            ("    if(entered)return 'arrival';", "    if(entered)return null;"),
            (
                "    if(!able(S)&&!retreat&&aboms.every(id=>!able(id)))return 'no-retreat';",
                "",
            ),
        ],
    )
    patch(
        "icecrown_npcs",
        [
            (
                "  function legendaryWindow(){",
                """  function bringClose(pounce,left){
    const targets=monsters.filter(e=>e.hp>0&&visible(D,e.id,120)).map(e=>space.copy(e.id));
    if(!f2.arrangement.options.mobile||!targets.length||targets.some(t=>space.dist(space.copy(D),t)<=15))return left;
    const origin=space.copy(D),moves=space.stride(targets,left,pounce);
    if(moves.length){
      log('advance-dragon',{id:D,origin,moves,pounce,budget:left});
      return moves.at(-1).left;
    }
    return left;
  }
  function legendaryWindow(){""",
            ),
            (
                "&&dragon.legend>0&&monsters.some(e=>e.hp>0&&visible(D,e.id,15))){",
                """&&dragon.legend>0){
    space.walk.begin(D);bringClose(true,20);
    if(!monsters.some(e=>e.hp>0&&visible(D,e.id,15)))return;""",
            ),
            (
                "if(dragon.bonds==='unbound')for(let j=0;j<3;j++)rend();",
                """if(dragon.bonds==='unbound'){
      space.walk.begin(D);let left=40;
      for(let j=0;j<3;j++){left=bringClose(false,left);rend();}
    }""",
            ),
            (
                "if(route!=='slot'&&",
                "if(route!=='slot'&&!(route==='cantrip'&&id==='Warlock'&&spell==='Eldritch Blast')&&",
            ),
            (
                "||m.actor.slotTurn)return null;",
                "||(m.actor.slotTurn&&route!=='cantrip'&&route!=='intervention'))return null;",
            ),
            (
                "    if(choice==='approach-door'){",
                """    if(before.zone!==positions(id))choice=healerChoice(view(true),plan);
    if(choice==='approach-door'){""",
            ),
            (
                "const boundaryStop=extra.cut();",
                """const boundaryStop=extra.resolution().gap||
        (extra.cut()==='no-actor'? 'stranded':(step%n===0&&extra.terminal()?'settled':null));""",
            ),
            (
                "simpleEnemySave(day,target,dc,2,-1,false,",
                "simpleEnemySave(day,target,dc,2,-1,caster==='Svalna',",
            ),
        ],
    )
    patch(
        "icecrown_finish_policy",
        [("save:['str','dex'", "mr:print.name==='Sister Svalna',save:['str','dex'")],
    )
    patch("rescue_engine", [("warning: options.alarm,", "warning: api.heard(w),")])
    patch(
        "rescue_life",
        [
            (
                "assert.equal(steps.length, path.length);",
                "if(!able(id))return true;assert.equal(steps.length,path.length);",
            )
        ],
    )
    return native.seal(parent.parent, files)


def build(root):
    loadout = kit.build(root / "loadout")
    return {k: bind(v, loadout) for k, v in base.build(root).items()}


def scripts():
    scripts = base.parent.scripts()
    scripts["aftermath_crown_probe.mjs"] = (HERE / "joined_play.mjs").read_bytes()
    return scripts


def sources():
    out = {}
    for t in ("src", "cn"):
        src = ROOT / f"5etools-{t}/data"
        ch = json.loads((src / "book/book-xphb.json").read_bytes())["bookData"][0][
            "data"
        ]
        out[t] = [
            digest(ch[1]["entries"][16]["entries"][7]["entries"][2]),
            digest(ch[1]["entries"][16]["entries"][3]["entries"][9]),
            digest(ch[7]["entries"][3]["entries"][4]["entries"][3]),
        ]
        for file, key, i in (
            ("bestiary/bestiary-icc", "monster", 18),
            ("spells/spells-xphb", "spell", 82),
            ("conditionsdiseases", "status", 2),
            ("actions", "action", 31),
            ("variantrules", "variantrule", 180),
            ("spells/spells-xphb", "spell", 117),
            ("spells/spells-xphb", "spell", 241),
            ("optionalfeatures", "optionalfeature", 1),
            ("bestiary/bestiary-wow", "monster", 37),
        ):
            out[t].append(
                digest(json.loads((src / (file + ".json")).read_bytes())[key][i])
            )
    require(
        out == json.loads((HERE / "joined_sources.json").read_bytes()),
        "different rules",
    )
    return out


def label(pilot):
    return {
        "rankEligible": False,
        "primary": "follow",
        "pilot": pilot,
        "parent": base.label(),
        "inputs": digest(list(schedule(pilot))),
        "sources": sources(),
        "observers": {n: sha(b) for n, b in scripts().items()},
        "engine": {
            n: sha((HERE / n).read_bytes())
            for n in (
                "joined_dragon.mjs",
                "joined_hall.mjs",
                "joined_trials.py",
                "joined_support.mjs",
                "joined_loadout.py",
                "plague_choices.py",
            )
        },
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    a = p.parse_args()
    runner.execute(
        a.out.resolve(),
        a.workers,
        "4A",
        label(a.pilot),
        scripts(),
        build,
        lambda: schedule(a.pilot),
        base.parent.key,
    )
