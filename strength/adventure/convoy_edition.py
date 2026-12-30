"""Sealed three-person continuation of 1A. Stable seat IDs even when a member leaves."""

from pathlib import Path

from . import priority_runs as base
from .chain_catalog import require
from .continuity_edition import opened, seal

HERE = Path(__file__).parent
ed = base.trial.stage.ed
PEOPLE = ("wizard", "cleric", "warlock", "rogue")


def change(files, path, changes):
    for entry in changes:
        old, new, *n = entry
        prior = files[path].decode()
        require(prior.count(old) == (n[0] if n else 1), "split binding drift " + old)
        files[path] = prior.replace(old, new).encode()


def arrivals(files):
    f = ed.DAY
    change(
        files,
        f,
        [
            (
                "  const edges=[",
                "  const edges=[['junction','cart-road',264],['cart-road','village',12*5280-264],",
            ),
            ("const wagonStage=(from,to)=>itinerary", "const wagonStage=(from,to)=>!driver&&itinerary"),
            (
                "if(plan.order==='pursue')paidRoad('retrieve-oxen');",
                "if(!driver&&plan.order==='pursue')paidRoad('retrieve-oxen');",
            ),
            ("if(trip.received!==null)return;", "if(driver||trip.received!==null)return;"),
            (
                "  function beforeDen(){",
                (HERE / "convoy_dispatch.js.inc").read_text() + "  function beforeDen(){",
            ),
            ("ids.filter(k=>!actor(k).dead)", "atWork().filter(k=>!actor(k).dead)", 2),
            ("ids.filter(k=>able(actor(k)))", "atWork().filter(k=>able(actor(k)))"),
            (
                "ids.filter(id=>!['rogue',journal().snare.id].includes(id))",
                "atWork().filter(id=>![cutter(),journal().snare.id].includes(id)).concat(porters().filter(t=>at(t.id)==='snare'&&able(t)).map(t=>t.id)).slice(0,2)",
            ),
            ("const lead=()=>ids.filter", "const lead=()=>atWork().filter"),
            ("const together=z=>ids.every", "const together=z=>atWork().every"),
            (
                "const packBlade=()=>",
                "const cutter=()=>driver==='rogue'?'warlock':'rogue';\n  const packBlade=()=>",
            ),
            (
                "held(packBlade())==='rogue'&&at('rogue')===z&&able(actor('rogue'))",
                "held(packBlade())===cutter()&&at(cutter())===z&&able(actor(cutter()))",
            ),
            ("o.actorId==='rogue'&&together", "o.actorId===cutter()&&together", 2),
            ("const p=actor('rogue').p;", "const p=actor(cutter()).p;"),
            (
                "custody',entityId:packBlade(),fromHolder:'rogue'",
                "custody',entityId:packBlade(),fromHolder:cutter()",
            ),
            ("gather('rogue',owner)", "gather(cutter(),owner)"),
            *[
                ("doRoad('rogue','" + k + "')", "doRoad(cutter(),'" + k + "')")
                for k in ("cut", "collect", "leave")
            ],
            ("?mobile():ids)", "?mobile():atWork())", 3),
            ("to==='h6'?ids.map", "to==='h6'?atWork().map"),
            ("Math.min(...ids.map(id=>actor(id).p.speed)", "Math.min(...atWork().map(id=>actor(id).p.speed)"),
            ("seconds+npc.standingDelay(ids)", "seconds+npc.standingDelay(atWork())"),
            ("Object.fromEntries(ids.filter(i=>i!==id)", "Object.fromEntries(atWork().filter(i=>i!==id)"),
            ("if(!id||!able(actor(id)))return false;", "if(!id||id===driver||!able(actor(id)))return false;"),
            ("const id=ids.find(who=>view(who).attempts", "const id=atWork().find(who=>view(who).attempts"),
            (
                "need(ids.includes(id),'party observations only')",
                "need(id!==driver&&ids.includes(id),'party observations only')",
            ),
            (
                "if(ids.some(id=>h.party.rests.state(id).active",
                "if(atWork().some(id=>h.party.rests.state(id).active",
            ),
            (
                "const next=Math.max(s.now,...ids.map(id=>s.nextOwnTurnAt(id)))",
                "const next=Math.max(s.now,...atWork().map(id=>s.nextOwnTurnAt(id)))",
                2,
            ),
            (
                "readyBody:()=>{journal().ready={at:s.now,body:body()};},ids,",
                "readyBody:()=>{journal().ready={at:s.now,body:body()};},depart,get ids(){return atWork();},",
            ),
            ("    if(!p.processCaptive('depart'))", "    p.depart();\n    if(!p.processCaptive('depart'))"),
            (
                "ambush:{edition,stock,held,position",
                "ambush:{detached:()=>driver,edition,stock,held,position",
            ),
            (
                "light>s.now+480&&able(actor('cleric'))",
                "light>s.now+480&&driver!=='cleric'&&able(actor('cleric'))",
            ),
            (
                "i=>permissions.accepted&&deal.equip&&!written.has(i+'-torch')",
                "i=>(permissions.accepted||driver==='cleric'&&at(i)==='threshold'&&i==='warlock')&&deal.equip&&!written.has(i+'-torch')",
            ),
            (
                "||!act('light'))return stop('approach-open');",
                "||!(act('light')||act('ignite')))return stop('approach-open');",
            ),
        ],
    )


def participants(files):
    # Only this one departure is admissible. Exclusion from initiative does
    # not renumber the PC, use an extra seat, mutate the roster or fake a death.
    change(
        files,
        "adventure/battle_clock.mjs",
        [
            (
                "      const o=options(input,ids);",
                """      const driver=npcRegistry?.detached?.()??null;
      const present=ids.filter(i=>roster[i].id!==driver);
      if(driver)must(npc&&['h6','h7','h8'].includes(zone)&&present.length===3,'invalid detached seat');
      const o=options(input,Object.freeze(present));""",
            ),
            (
                "must(roster.every(m=>!m.actor.away&&(",
                """must(roster.every(m=>m.id===driver?
          ['cart-road','village'].includes(positions.find(p=>p.id===m.id)?.at):!m.actor.away&&(""",
            ),
        ],
    )
    change(
        files,
        "adventure/ambush_turns.mjs",
        [
            ("bearers,deal,reportRun})", "bearers,deal,reportRun,detached})"),
            (
                "  register(day,ids);",
                """  register(day,ids);
  const localPC=i=>ids[i]!==detached();
  const canAct=(t,i)=>localPC(i)&&able(t);""",
            ),
            ("return Object.freeze({actors:[...all.map", "return Object.freeze({detached,actors:[...all.map"),
            ("if(id===actor||day.party[i].dead)", "if(!localPC(i)||id===actor||day.party[i].dead)"),
            ("const start=ids[0];", "const i=ids.findIndex((_,j)=>localPC(j)),start=ids[i];"),
            ("validatePosition(room,pc[0],units);", "validatePosition(room,pc[i],units);"),
            ("room,point:pc[0],units,actor:start", "room,point:pc[i],units,actor:start"),
            ("day.party.flatMap((a,i)=>able(a)?", "day.party.flatMap((a,i)=>canAct(a,i)?"),
            (
                "...day.party.map((t,j)=>({t,id:ids[j],xy:pc[j]}))",
                "...day.party.flatMap((t,j)=>localPC(j)?[{t,id:ids[j],xy:pc[j]}]:[])",
            ),
            ("day.party.some((b,j)=>j!==i&&able(b)", "day.party.some((b,j)=>j!==i&&canAct(b,j)"),
            ("day.party.filter(able).length", "day.party.filter(canAct).length"),
            (
                "day.party.filter(a=>able(a)&&a.hp*2>a.p.hp)",
                "day.party.filter((a,i)=>canAct(a,i)&&a.hp*2>a.p.hp)",
            ),
            ("ids.filter((k,i)=>!day.party[i].dead)", "ids.filter((k,i)=>localPC(i)&&!day.party[i].dead)"),
            (
                "roster.every(m=>m.actor.dead||positions.some",
                "roster.every(m=>m.id===detached()||m.actor.dead||positions.some",
            ),
            ("roster.every(m=>positions.some", "roster.every(m=>m.id===detached()||positions.some"),
            ("day.party.some(able)", "day.party.some(canAct)", 4),
            *(
                [
                    (
                        "if(!able(a)||!a.react||!a.prepared.has(spell)",
                        "if(id===detached()||!able(a)||!a.react||!a.prepared.has(spell)",
                    )
                ]
                if b"function protect(" in files["adventure/ambush_turns.mjs"]
                else []
            ),
            ("const spell=seen&&well.feather", "const spell=localPC(0)&&seen&&well.feather"),
            (
                "const member=tag==='pc',who=",
                "if(tag==='pc')need(localPC(i),'remote initiative');\n          const member=tag==='pc',who=",
            ),
            (
                "const who=kind==='pc'?ids[i]",
                "if(kind==='pc')need(localPC(i),'remote initiative');\n        const who=kind==='pc'?ids[i]",
            ),
        ],
    )


def build(dest, parent):
    files = opened(parent)
    arrivals(files)
    participants(files)
    change(
        files,
        ed.CASE,
        [
            (
                "  return {haul,checkpoint,",
                (HERE / "convoy_proof.js.inc").read_text() + "  return {haul,checkpoint,",
            )
        ],
    )
    return seal(dest, files)
