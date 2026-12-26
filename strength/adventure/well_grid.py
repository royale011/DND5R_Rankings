"""Repair the shared continuous approach in a separate, grid-aware full execution."""

import base64
import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import well_address as source
from . import well_paired as old
from . import well_repeat as panel
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
SCENE = source.ROOM
ARMS = old.ARMS


def build(work, parent):
    require(not work.resolve().is_relative_to(ROOT.resolve()), "external")
    work.mkdir(exist_ok=True)
    files = opened(parent)
    files["adventure/well_floor.mjs"] = (HERE / "well_floor.mjs").read_bytes()
    files[SCENE] = b"import {reach,plan,validatePosition} from './well_floor.mjs';\n" + files[SCENE]
    kit = (HERE / "well_floor.js.inc").read_text()
    install(
        files,
        SCENE,
        [
            ("  let frame=null,current=null", kit + "  let frame=null,current=null"),
            ("'Yeemik','h6',[30,0,10]", "'Yeemik','h6',[30,-5,10]"),
            (
                "    const rs=local(),foes=rs.map(r=>r.e);",
                "    checkLine(which);\n    const rs=local(),foes=rs.map(r=>r.e);",
            ),
            ("    signs:soFar,marchOrder,", "    frontLog:()=>frontLog,signs:soFar,marchOrder,"),
            (
                "const moved=advanceRoom(r.xy,t,speed);r.xy=moved.point;",
                "const moved=frontMove(r.id,r.xy,t,speed);r.xy=moved.point;",
            ),
            (
                "r.xy=towards(r.xy,goal,speed*2);const escaped",
                "const path=frontMove(r.id,r.xy,goal,speed*2,0,true);r.xy=path.point;const escaped",
            ),
            ("from,to:r.xy,feet:dist(from,r.xy),speed,escaped", "from,to:r.xy,feet:path.feet,speed,escaped"),
            (
                "moved=advanceRoom(r.xy,guide.xy,2*speed,0);",
                "moved=frontMove(r.id,r.xy,guide.xy,2*speed,5,true);",
            ),
            (
                "pc[i]=towards(pc[i],guide.xy,movement);",
                "const path=frontMove(ids[i],pc[i],guide.xy,movement);pc[i]=path.point;",
            ),
            ("feet:dist(from,pc[i]),speed:p.speed", "feet:path.feet,speed:p.speed"),
            (
                "approachGuide:i=>{pc[i]=[...guide.xy];prone.delete(ids[i]);}",
                "approachGuide:i=>{pc[i]=[25,0,5];prone.delete(ids[i]);}",
            ),
        ],
    )
    # Replace ranges in the front controller only. H8 has its own tile
    # units, payment, vertical sight and movement audit.
    js = files[SCENE].decode()
    first = js.index("  function hitPC")
    end = js.index("  // End the old exchange", first)
    section = js[first:end]
    require("dist(r.xy,pc[i])" in section and "dist(pc[i],t.xy)" in section, "front moved")
    section = section.replace("dist(", "distance(")
    files[SCENE] = (js[:first] + section + js[end:]).encode()
    install(
        files,
        source.HARNESS,
        [
            (
                "  return {addressed:receipt(),q,start,first,reply",
                """  const front=t.referee.registry.frontLog();
  const combat=[];
  let room=null;
  for(const e of prefix){
    const v=e.detail;
    if(!v)continue;
    if(v.action==='encounter-start')room=v.room;
    if(!room)continue;
    if(v.target&&ids.includes(e.actorId)&&Number.isFinite(v.range)){
      assert.ok(v.range>=5);
      combat.push([room,e.actorId,v.action,v.target,v.range,v.damage?.hpBefore??null,v.damage?.hpAfter??null]);
    }
    if(v.attacks)for(const strike of v.attacks){
      assert.ok(strike.range>=5);
      combat.push([room,e.actorId,v.action,strike.target,strike.range,null,null]);
    }
  }
  return {front,combat,addressed:receipt(),q,start,first,reply""",
            )
        ],
    )
    # Freeze the H6/H8 recovery intervention to a comparable event in that
    # room. The same team may have spent longer interviewing a witness.
    install(
        files,
        source.CHAPTER,
        [
            ("  let treating=null;", "  let treating=null;\n  const careCount=new Map();"),
            (
                "const die=kit?null:advantage('medicine',20,i,target,ctx.startedAt);",
                """const scene=treating?'shaft-foot':at(i);
      const key=[scene,i,target].join('/');
      const order=kit?null:1+(careCount.get(key)??0);
      const die=kit?null:advantage('medicine',20,scene,i,target,order);""",
            ),
            (
                "return apply([],{kit,die,target,ok:kit||die+equipped(i).mod.Medicine>=10});",
                "return apply([],{kit,die,target,...(!kit&&{scene,order}),ok:kit||die+equipped(i).mod.Medicine>=10});",
            ),
            (
                "      if(p.kit)stock.kit--;\n      if(p.ok){",
                """      if(p.kit)stock.kit--;
      else careCount.set([p.scene,ctx.actorId,p.target].join('/'),p.order);
      if(p.ok){""",
            ),
        ],
    )
    return seal(work, files)


def cases(side):
    orig = source.follow.questions("exit", side)
    extra = panel.cases("exit", side)
    return orig + extra


def play(out, versions, qs, side, n):
    results = {}
    for level in (0,) if side == "full" else (1, 2):
        name = versions[str(level or "main")]
        p = out / "programs" / name
        verify_bundle(p, name)
        req = [q for q in qs if not level or q["level"] == level]
        if not req:
            continue
        batch = source.stone_days.jobs(
            [*source.stone_days.NODE, str(p / source.HARNESS), str(p), "event"], req, n, 2
        )
        for v in batch:
            x = json.loads(gzip.decompress(base64.b64decode(v, validate=True)))
            key = panel.address(x["q"])
            require(key not in results, "duplicate grid case")
            results[key] = x
        verify_bundle(p, name)
    rows = [results[panel.address(q)] for q in qs]
    require([r["q"] for r in rows] == qs, "changed cases")
    return rows


def run(folder, out, n, arms, limit=0):
    require(
        0 < n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()) and set(arms) <= set(ARMS),
        "external work",
    )
    out.mkdir(exist_ok=True)
    prior = load(folder, "links")
    versions = {
        k: build(out / "programs", folder / "programs" / prior["shared-" + k]).name for k in old.ROOTS
    }
    if not (out / "links.gz").exists():
        record(out, "links", versions)
    require(load(out, "links") == versions, "program drift")
    for tag in arms or ("exit", *(k for k in ARMS if k != "exit")):
        chosen = (
            None
            if tag == "exit"
            else {
                panel.address(x["q"])[:2]
                for s in old.main.SIDES
                for x in load(out, s + "-exit")
                if panel.witnessed(x)
            }
        )
        for side in old.main.SIDES:
            qs = cases(side)
            if limit:
                qs = qs[:limit]
            if chosen is not None:
                qs = old.questions([{"q": q} for q in qs], chosen, tag)
            data = play(out, versions, qs, side, n)
            key = side + "-" + tag
            record(out, key, data)
            print(key, len(data), sum(r["delivered"] for r in data), digest(data), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4:])
