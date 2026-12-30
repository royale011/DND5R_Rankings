"""Pressure test: let survivors who held the street resume the same trip without a replacement."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import wagon_street as street
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .ritual_trials import load, record

trial = street.trial
ed = trial.ed


def eligible(x):
    t = x["haul"].get("street")
    return bool(
        t
        and t["result"]["finished"]
        and not t["result"]["lost"]
        and not t["marched"]
        and any(v[1] for v in t["after"])
    )


def build(dest, parent):
    files = opened(parent)
    dest.mkdir(exist_ok=True)
    install(
        files,
        "adventure/battle_clock.mjs",
        [("['h7','h8'].includes(zone)&&m.actor.dead", "['h6','h7','h8'].includes(zone)&&m.actor.dead")],
    )
    install(
        files,
        ed.ROOM,
        [
            (
                "roster.every(m=>positions.some(p=>p.id===m.id&&p.at===zone))",
                "roster.every(m=>m.actor.dead||positions.some(p=>p.id===m.id&&p.at===zone))",
            ),
        ],
    )
    s = files[ed.DAY].decode()
    require(s.count("(permissions.freed||atFoot)?mobile():ids") == 3, "different crew")
    files[ed.DAY] = s.replace(
        "(permissions.freed||atFoot)?mobile():ids",
        "(permissions.freed||atFoot||trip.street?.marched)?mobile():ids",
    ).encode()
    install(
        files,
        ed.DAY,
        [
            ("    if(mobile().length!==ids.length)return false;", "    info.survivors=mobile();"),
            (
                "    if(!foot()||mobile().length!==ids.length)return false;",
                "    if(!foot()||mobile().length===0)return false;",
            ),
            (
                "      for(const id of ids)h.party.rests.begin(id,'short');",
                "      for(const id of mobile())h.party.rests.begin(id,'short');",
            ),
            (
                "      for(const id of ids){\n        const r=h.party.rests.finish(id);",
                "      for(const id of mobile()){\n        const r=h.party.rests.finish(id);",
            ),
            (
                "  const cutting=z=>",
                """  const cutter=()=>journal().blade?held(packBlade()):null;
  const cutting=z=>""",
            ),
            (
                "held(packBlade())==='rogue'&&at('rogue')===z&&able(actor('rogue'))",
                "ids.includes(cutter())&&at(cutter())===z&&able(actor(cutter()))",
            ),
            ("o.actorId==='rogue'&&together('snare')", "o.actorId===cutter()&&together('snare')"),
            ("const p=actor('rogue').p;", "const p=actor(cutter()).p;"),
            ("doRoad('rogue','cut')", "doRoad(cutter(),'cut')"),
            ("o.actorId==='rogue'&&together('threshold')", "o.actorId===cutter()&&together('threshold')"),
            ("entityId:packBlade(),fromHolder:'rogue'", "entityId:packBlade(),fromHolder:cutter()"),
            ("doRoad('rogue','leave')", "doRoad(cutter(),'leave')"),
            (
                "  const legTimes=",
                """  // The scimitar was retrieved for the party at the junction.
  // Move this one item only, before leaving its former carrier in town.
  localTask('take-cutter','captive-blade',id=>at(id)==='village'&&trip.street?.marched&&
      journal().blade&&id!==cutter()&&at(cutter())==='village'&&roomFor(id)>=3,
    ctx=>apply([custody(packBlade(),cutter(),ctx.actorId,'village')],{source:cutter()}),
    (ctx,{payload})=>{trip.street.handoff={from:payload.source,to:ctx.actorId,at:ctx.now};});
  function prepareTools(){
    if(!journal().blade||mobile().includes(cutter())&&cutter()!==lead())return;
    const who=mobile().filter(i=>i!==lead()&&roomFor(i)>=3).sort((a,b)=>equipped(b).stat[1]-equipped(a).stat[1])[0];
    if(!who)return;
    const d=view(who).attempts.find(e=>e.adapterId==='take-cutter');
    need(d,'no transfer');
    const delay=start(who,d);wait(s.now+delay);
    need(lastAction(who)?.status==='completion'&&cutter()===who,'no blade');
  }
  const legTimes=""",
            ),
            (
                "info.fit=body();info.marched=true;info.leave=s.now;",
                "info.fit=body();info.marched=true;prepareTools();info.leave=s.now;",
            ),
            ("const together=z=>ids.every", "const together=z=>mobile().length>0&&mobile().every"),
            (
                "const all=views();if(all.every(ableView))return true;",
                "const all=views().filter(v=>!v.observation.own.state.dead);if(all.length&&all.every(ableView))return true;",
            ),
            (
                "const lifted=ids.filter(id=>!['rogue',journal().snare.id].includes(id));",
                """const lifted=mobile().filter(id=>![cutter(),journal().snare.id].includes(id));
    for(const b of porters())if(lifted.length<2&&at(b.id)==='snare'&&able(b))lifted.push(b.id);""",
            ),
            (
                "if(j[stage].outcome==='caught'){",
                """if(j[stage].outcome==='caught'){
      if(id===cutter()||!cutting(stage))return false;""",
            ),
            (
                "if(!go('threshold')||!p.processCaptive('threshold')||!act('light'))return stop('approach-open');",
                """if(!go('threshold')||!p.processCaptive('threshold')||!(act('light')||act('light-entry')))return stop('approach-open');""",
            ),
            (
                "  const legTimes=",
                """  // Carry one's own lit torch to the entrance and set it down on
  // arrival. A later departure needs a paid light of its own.
  localTask('light-entry','Torch',id=>at(id)==='threshold'&&held(id+'-torch')===id&&
    held(id+'-tinderbox')===id&&!written.has(id+'-torch')&&!npc.status().h6.started,
    ()=>apply(),ctx=>{
      written.add(ctx.actorId+'-torch');light=ctx.now+H;
      trip.street.lamp={who:ctx.actorId,until:light,at:ctx.now};
    });
  const legTimes=""",
            ),
            (
                "return apply([transfer(from,to,roster,ctx.positions,cargoWeight,capacity+(movesCart?freight.draft:0))],",
                """const effects=[transfer(from,to,roster,ctx.positions,cargoWeight,capacity+(movesCart?freight.draft:0))];
    if(to==='h6'&&trip.street?.lamp&&!npc.status().h6.started){
      const bearer=trip.street.lamp.who;
      effects.push(custody(bearer+'-torch',bearer,null,'h6'));
    }
    return apply(effects,""",
            ),
            (
                "    if(trip.street&&!trip.street.marched)",
                "    if(trip.street&&(!trip.street.marched||!b.h6.started))",
            ),
        ],
    )
    return seal(dest, files)


def run(base, out, n):
    require(1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external")
    out.mkdir(exist_ok=True)
    codes = {k: build(out / "programs", base / "programs" / v).name for k, v in load(base, "links").items()}
    if (out / "links.gz").exists():
        require(load(out, "links") == codes, "drift")
    else:
        record(out, "links", codes)
    for timing in street.TIMES:
        for side in trial.SIDES:
            key = timing + "-" + side
            qs = [x["q"] for x in load(base, key) if eligible(x)]
            print(key, len(qs), flush=True)
            if (out / (key + ".gz")).exists():
                continue
            data = ed.ed.grid.play(out, codes, qs, side, n)
            record(out, key, data)
            print(
                key,
                sum(bool(x["checkpoint"]["openH6"]) for x in data),
                sum(x["delivered"] for x in data),
                flush=True,
            )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
