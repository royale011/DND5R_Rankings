"""Extend only the 1A child of the audited target comparison."""

import json
import tempfile
from pathlib import Path

from strength.storage import ROOT

from . import crag_records
from . import field_edition_choices as sites
from .chain_catalog import require
from .continuity_edition import install, opened
from .live_pilot import refresh_runtime_manifests, sha, tree, write
from .validation import encode, verify_bundle

HERE = Path(__file__).parent
SOURCE = "adventure/ambush.mjs"
ARENA = "adventure/ambush_turns.mjs"


def edition(work, source):
    require(not work.resolve().is_relative_to(ROOT.resolve()), "external only")
    work.mkdir(exist_ok=True)
    files = opened(source)
    crag_records.materialize(files)
    files["adventure/crag_terms.mjs"] = (HERE / "crag_terms.mjs").read_bytes()
    files[ARENA] = b"""import {face} from './outpost_gate.mjs';
import {route as findPath,cost as measure,deployment} from './crag_terms.mjs';
const distCell=(a,b)=>Math.max(Math.abs(a[0]-b[0]),Math.abs(a[1]-b[1]));
""" + files[ARENA]
    install(
        files,
        ARENA,
        [
            ("policy,held,position,bearers}", "policy,held,position,bearers,deal,reportRun}"),
            (
                "  const adapter={id:'ambush-source'",
                (HERE / "crag_room.js.inc").read_text() + "  const adapter={id:'ambush-source'",
            ),
            (
                "  function open(which,zone,now,positions){",
                """  function open(which,zone,now,positions){
    if(which==='h7'||which==='h8')return chamber(which,zone,now,positions);""",
            ),
            (
                "actors:[...all.map(r=>r.actor),...extraActors]",
                """actors:[...all.map(r=>r.actor),...rear.map(r=>r.actor),...extraActors],
    signs:soFar,marchOrder,formLine:order=>{queueOrder=order.slice()},cleared:key=>!!encounters[key]?.finished&&!encounters[key].lost&&!fighters(key).length,
    interior:()=>structuredClone(roomState),killed:()=>figure('Klarg').e.hp<=0,
    canAid:(id,patient)=>{
      const a=pc[ids.indexOf(id)],b=pc[ids.indexOf(patient)];
      return a.length===3?near(a,b):measure(deal.grid,a,b)<=5;
    },
    warned(at){const r=figure('courier');need(r.escaped&&at===roomState.alertAt,'wrong runner');
      r.zone='h8';r.xy=[26,13];r.escaped=false;r.e.sceneDeparted=false;roomState.warned=true;}
    """,
            ),
        ],
    )
    body = files[ARENA].decode()
    phrase = "current==='road'?'junction':'h6'"
    require(body.count(phrase) == 3, "different dropped weapon locations")
    files[ARENA] = (
        body.replace(phrase, "current==='road'?'junction':current")
        .replace(
            "roomState.alertAt=frame.now+6;", "roomState.alertAt=frame.now+6;reportRun(roomState.alertAt);"
        )
        .encode()
    )
    files[SOURCE] = b"""import {face} from './outpost_gate.mjs';
import {offer,bargain,climb} from './crag_terms.mjs';
""" + files[SOURCE]
    install(
        files,
        SOURCE,
        [
            ("openAmbush({level=1,seed=1,", "openAmbush({deal=null,level=1,seed=1,"),
            (
                "  const stock={arrows:20",
                "  need(deal&&deal.seed===seed,'missing conditions');\n  const stock={arrows:20",
            ),
            (
                "    if(i<=1)kit.pouch",
                """    if(deal.equip){
      kit.torch=lend(id,'Torch',id+'-torch');
      kit.tinder=lend(id,'Tinderbox',id+'-tinderbox');
      if(i===2)kit.pouch=lend(id,'Component Pouch',id+'-pouch');
    }
    if(i<=1)kit.pouch""",
            ),
            (
                "const roomCleared=()=>npc.status().h6.finished",
                "const roomCleared=()=>permissions.freed||npc.status().h6.finished",
            ),
            (
                "  const edges=[['approach'",
                """  const startAction=start;
"""
                + (HERE / "crag_actions.js.inc").read_text()
                + """  const edges=[['h6','h7',120],['h7','h8',60],['h8','h7',60],['h7','h6',120],['h6','h8',120],['h8','h6',120],['approach'""",
            ),
            (
                "    const roster=[...ids,...followers",
                "    const roster=[...(permissions.freed?mobile():ids),...followers",
            ),
            (
                "if(ids.some(id=>!able(actor(id)))){lostPosition",
                "if((permissions.freed?mobile():ids).some(id=>!able(actor(id)))){lostPosition",
            ),
            (
                "if(ids.some(id=>at(id)!==from||!able(actor(id))))return no(",
                "if((permissions.freed?mobile():ids).some(id=>at(id)!==from||!able(actor(id))))return no(",
            ),
            (
                "ambush:{edition,stock,held,position,bearers,sourceStatus:",
                "ambush:{edition,stock,held,position,bearers,deal,reportRun:t=>schedule('warn-chief',t),sourceStatus:",
            ),
            ("    if(b.h6.gap)material.push", "    if(!permissions.freed&&b.h6.gap)material.push"),
            (
                "if(b.h6.lost&&b.active.length)material.push",
                "if(!permissions.freed&&b.h6.lost&&b.active.length)material.push",
            ),
            (
                "  wait(0);",
                (HERE / "crag_policy.js.inc").read_text()
                + """
  function returnGuideNow(){
    const player=Object.freeze({ids:mobile(),now:()=>s.now,inCombat:()=>s.nativeActive,view,start,lastAction,wait,enter,restStart,restFinish,unresolvedMobility});
    const outcome=playAmbush({player,result},{home:true,finish:false,rest:false});
    return outcome.controller.stopped;
  }
  wait(0);""",
            ),
            ("referee:Object.freeze({registry:npc})", "referee:Object.freeze({registry:npc,negotiate})"),
            ("playAmbush(t,{returnGuide=true,", "playAmbush(t,{home=false,returnGuide=true,"),
            (
                "    let all=views();\n    if(all.every(v=>v.observation.visible.at==='approach'))",
                """    let all=views();
    if(!home){
    if(all.every(v=>v.observation.visible.at==='approach'))""",
            ),
            ("    if(!secureGuide()||", "    }\n    if(!secureGuide()||"),
        ],
    )
    install(
        files,
        "adventure/battle_clock.mjs",
        [
            (
                "!m.actor.away&&positions.find(p=>p.id===m.id)?.at===zone",
                "!m.actor.away&&(positions.find(p=>p.id===m.id)?.at===zone||(['h7','h8'].includes(zone)&&m.actor.dead))",
            )
        ],
    )
    # The pre-existing round and turn boundaries remain native. Only the new
    # encounter has addressed initiative and the two directional surprises.
    runtime = json.loads(files["packet.json"])["combatPath"]
    install(
        files,
        runtime,
        [
            (
                "const roll=barbsFace(day.party[i],rng,p.cls==='Barbarian'",
                "const roll=o.denInit?o.denInit('pc',i):barbsFace(day.party[i],rng,p.cls==='Barbarian'",
            ),
            (
                "const face=dice.die(20);const init=e.m.initEdge",
                "const face=o.denInit?o.denInit('enemy',i):dice.die(20);const init=e.m.initEdge",
            ),
        ],
    )
    with tempfile.TemporaryDirectory(dir=work) as temp:
        d = Path(temp) / "content"
        for path, v in files.items():
            write(d / path, v)
        refresh_runtime_manifests(d)
        m = encode(tree(d))
        target = work / sha(m)
        write(d / "manifest.json", m)
        if not target.exists():
            d.rename(target)
    verify_bundle(target, target.name)
    return target


def build(work):
    work.mkdir()
    _, parent = sites.episode(work, "1A")
    return edition(work / "chapters", parent)
