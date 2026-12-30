"""Conditional follow-ups for an empty quiver, a second patient and a spent cleric."""

import json
import sys
from pathlib import Path

from . import burden_sheets, rejoin
from . import horizon_watch as stock
from . import vault_fresh as fresh
from . import vault_ready as prior
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

HERE = Path(__file__).parent
PARENT = fresh.PARENT


def references():
    file = "class/class-cleric.json"
    records = {
        k: read(file, k)
        for k in ("/classFeature/28", "/classFeature/29", "/class/1/classTableGroups/0")
    }
    for level in (9, 10):
        wear = burden_sheets.kit("Cleric", level)
        require(
            ["Amulet", 1, 100] in wear["items"]
            and records["/class/1/classTableGroups/0"]["rows"][level - 1][0] == 3,
            "wrong cleric",
        )
    records["worn"] = read("items.json", "/item/76")
    records["stock"] = [stock.kit(n) for n in (9, 10)]
    return records


def build(root):
    p = root / "vault" / PARENT
    if not p.exists():
        p = prior.build(root)
    require(p.name == PARENT, "late fallback")
    f = opened(p)
    f["symbol.json"] = encode(references())
    marker = "  const world=mutation('doomvault-world'"
    source = (HERE / "vault_spark.js.inc").read_text()
    # Initial item list must be complete before the session binds custody.
    add = "  const npc=new Map();"
    line = "  if(proposal.amulet)initialItems.push({id:resource,kind:'item',holder:'cleric'});"
    change(
        f,
        "doomvault.mjs",
        [
            (add, line.replace("id:resource", "id:'cleric-amulet'") + "\n" + add),
            (marker, source.replace(line, "") + marker),
        ],
    )
    change(
        f,
        "doomvault_approach.mjs",
        [
            ("  let ammo=20,", "  let ammo=w.proposal.spare?40:20,"),
            (
                "session().position('arrows').holder===id&&ammo>0;",
                """session().position('arrows').holder===id&&ammo>0&&
    (!w.proposal.spare||ammo>20||session().position('spare-arrows').holder===id&&session().position('spare-quiver').holder===id);""",
            ),
            (
                "  const keys=[];",
                """  if(w.proposal.spare)initialItems.push({kind:'item',id:'spare-arrows',holder:'rogue'},{kind:'item',id:'spare-quiver',holder:'rogue'});
  const keys=[];""",
            ),
        ],
    )
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            (
                "      if(!walkTo(p,id,'area32')||!walkTo(p,id,'area31'))return 'return to kelson';",
                """      if(!walkTo(p,id,'area32'))return 'court inaccessible';
      // The other casualty was actually examined. Do not leave without
      // checking whether that person can join. No future wake time is read.
      const pending=p.view(id).visible.assessed.filter(([,s])=>s==='stable').map(([g])=>g);
      if(options.meet&&pending.length){
        while(p.view(id).visible.assessed.some(([g,s])=>pending.includes(g)&&s==='stable')){
          const outcome=p.lookout(id,false);
          if(outcome!=='update')return outcome;
        }
        if(!march(p,['area32','area31'],[id,...pending]))return 'could not reunite';
      }else if(!walkTo(p,id,'area31'))return 'return to kelson';""",
            ),
            (
                "const waited=p.lookout(id,options.quietClock);",
                """const waited=p.view(id).visible.people.some(e=>e.id==='kelson'&&e.conscious)?
          'update':p.lookout(id,options.quietClock);""",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    return (
        prior.driver()
        .replace("proposal:{notice:", "proposal:{spare:q.spare,amulet:q.amulet,notice:")
        .replace("reachLaboratory(p,{check,", "reachLaboratory(p,{check,meet:q.meet,")
        .replace(
            "   else if(!gateWork(p,'g33',q.kind,phases))stop='holder unavailable';\n   else stop=deliverRoute(p);",
            """   else{
     if(q.amulet&&p.view(C).own.state.hp&&!p.view(C).own.state.slots.some(Boolean)&&
        !p.view(C).visible.enemies.some(x=>!x.down||x.unstable)){
       for(const who of [W,A,'rogue']){
         const observer=p.view(C).visible;
         if(observer.people.some(e=>e.id===who&&!e.conscious&&e.prone)){
            if(!select(p,C,'divine-spark',{target:who}))continue;
            if(p.view(who).own.state.hp){
              p.turn(who,v=>{
                if(v.visible.prone)return v.attempts.find(d=>d.adapterId==='stand')??null;
                const item=who===W?key:who==='rogue'?'shortbow':null;
                return item?v.attempts.find(d=>d.adapterId==='take'&&d.item===item&&d.channel==='free')??null:null;
              });
            }
         }
       }
     }
     if(!gateWork(p,'g33',q.kind,phases))stop='holder unavailable';
     else stop=deliverRoute(p);
   }""",
        )
        .replace(
            " return {q,news,",
            """ const sparks=r.history.filter(e=>e.kind==='spark-receipt');
 const channels=day.party.actors.find(m=>m.id===C).actor.channel;
 return {q,sparks,channels,news,""",
        )
    )


def cases(records):
    select = {}
    for v in records.values():
        q = v["q"]
        if (
            (not any(v["actors"][1][2]) and len(v["phases"]) > 1)
            or len(v["shots"]) >= 20
            or v["stop"] == "black gate approach"
        ):
            select[(q["level"], q["seed"], q["arm"])] = True
    for v in records.values():
        q = v["q"]
        if (q["level"], q["seed"], q["arm"]) in select:
            for amulet, spare, meet in (
                (False, False, False),
                (True, False, True),
                (False, True, True),
                (True, True, True),
            ):
                yield q | {"amulet": amulet, "spare": spare, "meet": meet}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    p = build(root)
    print(p.name, digest(driver()), flush=True)
    records = {}
    for q in fresh.cases(rejoin.frozen()):
        v = json.loads((root / "fresh" / (digest(q) + ".json")).read_bytes())
        require(
            v["q"] == q
            and v["code"] == fresh.PARENT
            and v["driver"] == digest(fresh.driver()),
            "wrong trigger",
        )
        records[digest(q)] = v
    rejoin.execute(root, int(sys.argv[2]), p, driver(), "spark", list(cases(records)))
