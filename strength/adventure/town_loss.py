"""Source-bound resupply assumptions for an actual return after a robbery."""

import json
import sys
from pathlib import Path

from . import town_runs as town
from .chain_catalog import read, require
from .validation import digest

change = town.change
HERE = Path(__file__).parent
BOOK, TURNS, LOG = town.BOOK, town.TURNS, town.LOG
BAGS = ("empty", "kept", "small", "advance", "mixed", "sponsor")
ITEMS = {
    "items-base.json": [7, 36, 49, 106, 157, 175, 177, 183],
    "items.json": [76, 507, 1015, 1786, 2397, 2416],
}
CREDIT = 4 * 1000


def stance(key):
    require(key in BAGS, "no such purchase")
    limit = {
        "empty": 0,
        "kept": 0,
        "small": 1000,
        "advance": CREDIT,
        "mixed": CREDIT,
        "sponsor": 12000,
    }[key]
    return {
        "theft": "loose" if key in ("kept", "mixed") else "strip",
        "limit": limit,
        "source": "none" if not limit else "credit",
        "arm": key,
    }


def prices():
    out = {}
    for name, items in ITEMS.items():
        for i in items:
            addr = ("/baseitem/" if name == "items-base.json" else "/item/") + str(i)
            x = read(name, addr)
            require(x["source"] == "XPHB" and x["value"] > 0, "wrong stock")
            out[x["name"]] = {
                "lb": x["weight"],
                "cp": x["value"],
                "ref": name + "#" + addr,
                "source": digest(x),
            }
    return out


def section(data, a, b):
    i = data.index(a)
    return data[i : data.index(b, i)]


def patch(files):
    store = prices()
    files["adventure/town_goods.mjs"] = (HERE / "town_goods.mjs").read_bytes()
    data = files[BOOK].decode()
    files[BOOK] = (
        "import {catalogue,sku,basket,retain} from './town_goods.mjs';\nconst prices="
        + json.dumps(store, sort_keys=True)
        + ";\n"
    ).encode() + files[BOOK]
    header = section(data, "  const held=id=>", "  const missing=")
    first = section(
        data,
        "      if(!go('junction')||!act('inspect-road')",
        "    p.prepareTrail('junction');",
    )
    change(
        files,
        BOOK,
        [
            (header, (HERE / "town_access.js.inc").read_text()),
            (
                "  function overnight(place,independent=false){",
                (HERE / "town_robbery.js.inc").read_text()
                + (HERE / "town_market.js.inc").read_text()
                + "  function overnight(place,independent=false){",
            ),
            (
                "const wagonStage=(from,to)=>!driver",
                "const wagonStage=(from,to)=>!trip.roadLoss&&!driver",
            ),
            (
                "    if(driver||trip.received!==null)return;",
                "    if(driver||trip.received!==null||trip.roadLoss)return;",
            ),
            (
                "    if(travel||unresolvedPosition)return [];",
                """    if(travel||unresolvedPosition)return [];
    if(trip.roadLoss&&z==='junction'&&(!trip.roadLoss.arrival||atFoot||trip.recon))return [{to:'village'}];""",
            ),
            (
                "    if(z==='village'&&plan.order==='deliver'&&metShop",
                "    if(z==='village'&&plan.order==='deliver'&&(metShop||trip.again?.awake)",
            ),
            (
                "    if(z==='junction'&&plan.order==='deliver'&&!metShop",
                "    if(z==='junction'&&plan.order==='deliver'&&!trip.roadLoss&&!metShop",
            ),
            (
                "  const roadClear=()=>npc.status().road.finished&&!npc.status().road.lost;",
                "  const roadClear=()=>!!trip.roadLoss?.left||npc.status().road.finished&&!npc.status().road.lost;",
            ),
            (
                "    action(id,id==='replace-arrows'?",
                "    action(id,id==='seek-news'?'wagon-tip':id==='replace-arrows'?",
            ),
            (
                "    if(b.road.lost)material.push({part:'*',reason:'Post-defeat robbery and new equipment route require a separate binding'",
                "    if(b.road.lost)material.push({part:'cargo',reason:'No verified recovery of the original wagonload'",
            ),
            (
                "  const blade=()=>npc.custody.available();",
                "  const blade=()=>trip.roadLoss?null:npc.custody.available();",
            ),
            (
                "  const packBlade=()=>'field-'+blade();",
                "  const packBlade=()=>trip.roadLoss?'sickle':'field-'+blade();",
            ),
            (
                "  const cutting=z=>!!journal().blade&&held(packBlade())",
                "  const cutting=z=>(!!journal().blade||trip.again?.cut)&&held(packBlade())",
            ),
            (
                "    const mod=p.stat[1];\n    const d=roadRoll(20,'snare'",
                "    const mod=trip.roadLoss?p.stat[0]+p.pb:p.stat[1];\n    const d=roadRoll(20,'snare'",
            ),
            (
                "    const damage=hit?mod+roadRoll(6,'snare','cut',i)+(d===20?roadRoll(6,'snare','crit',i):0):0;",
                """    const dice=trip.roadLoss?4:6;
    const damage=hit?Math.max(0,(trip.roadLoss?p.stat[0]:mod)+roadRoll(dice,'snare','cut',i)+(d===20?roadRoll(dice,'snare','crit',i):0)):0;""",
            ),
            (
                "entityId:packBlade(),fromHolder:cutter()",
                "entityId:resolveId(packBlade()),fromHolder:cutter()",
            ),
            (
                "entityId:weapon,fromHolder:null",
                "entityId:resolveId(weapon),fromHolder:null",
            ),
            (
                "const custody=(entityId,fromHolder,toHolder,zone)=>({kind:'custody',entityId,fromHolder",
                "const custody=(entityId,fromHolder,toHolder,zone)=>({kind:'custody',entityId:resolveId(entityId),fromHolder",
            ),
            (
                "for(const r of npc.runners())if(!queued.has(r.id))",
                "for(const r of npc.runners())if(!r.band&&!queued.has(r.id))",
            ),
            (
                "    const inv={canSpeak:true,",
                "    const inv={holySymbol:i===1&&holy(),canSpeak:true,",
            ),
            (
                "held:entities.filter(e=>held(e.id)===id)",
                "held:entities.filter(e=>(s?s.position(e.id).holder:e.holder)===id)",
            ),
            ("!m.minCp&&has('pouch')", "!m.minCp&&(has('pouch')||i===1&&holy())"),
            (
                "materials:held('cleric-pouch')===who",
                "materials:held('cleric-pouch')===who||holy()",
            ),
            (
                "const worn=i=>loans.filter(v=>held(v.entityId)===i).reduce((n,v)=>n+v.lb,0);",
                "const worn=i=>loans.filter(v=>!replaces.has(v.entityId)&&held(v.entityId)===i).concat(merchandise.filter(v=>s.position(v.code).holder===i)).reduce((n,v)=>n+v.lb,0);",
            ),
            (
                "  localTask('ignite','Torch',i=>(permissions.accepted",
                "  localTask('ignite','Torch',i=>(trip.again?.awake&&at(i)==='threshold'||permissions.accepted",
            ),
            (
                "stock,held,position,bearers,deal,reportRun",
                "stock,held,position,resolveId,bearers,deal,reportRun",
            ),
            (
                "player:Object.freeze({processCaptive,",
                "player:Object.freeze({toTown,refit,lit:()=>trip.again.light,back:()=>{trip.recon=true;},processCaptive,",
            ),
            (
                first,
                """      if(!go('junction')||!act('inspect-road'))return stop('road-not-cleared');
      need(!battle('road'),'not a robbery');
    }else throw Error('must begin on road');
    p.mark('robbed');
    p.toTown();
    p.refit();
    if(!go('junction')||!act('inspect-trail'))return stop('trail-unconfirmed');
    p.processCaptive('talk');
    p.mark('found-trail');
    if(!p.lit()){
       p.back();if(!go('village'))return stop('no-return');
       return stop('light-unresolved');
    }
    p.readyBody();
""",
            ),
        ],
    )
    native(files)
    change(
        files,
        LOG,
        [
            (
                "  return {q,",
                """  return {q,loss:trip.roadLoss,purchase:trip.again,routeHome:trip.recon,alarm:state.alarm,
    robbers:at.battle.enemies.filter(t=>t.id.startsWith('road-goblin')),extra:state.cuts,stockBefore:state.ready,""",
            )
        ],
    )


def native(files):
    from . import town_dice

    town_dice.patch(files)
    change(
        files,
        "adventure/rest.mjs",
        [
            (
                "  now(){const n=this.#clock();",
                (HERE / "town_knockout.js.inc").read_text()
                + "  now(){const n=this.#clock();",
            )
        ],
    )
    change(
        files,
        BOOK,
        [
            (
                "held,position,resolveId,bearers,deal,reportRun",
                "held,position,resolveId,bearers,deal,observeKO:(id,at)=>h.party.rests.observeKnockout(id,at),reportRun",
            )
        ],
    )
    path = "runtime/standard/tier-adventure-days/trial/actors.mjs"
    change(
        files,
        path,
        [
            (
                "    if(this.p.cls==='Wizard'&&!this.used.has('recovery')){",
                "    if(this.p.cls==='Wizard'&&!this.used.has('recovery')&&this.canReadOnRoad?.()!==false){",
            )
        ],
    )
    change(
        files,
        TURNS,
        [
            (
                "stock,sourceStatus,lightUntil,policy,held,position,bearers,deal",
                "stock,sourceStatus,lightUntil,policy,held,position,resolveId,bearers,deal,observeKO",
            ),
            (
                "knocked.set(ids[i],{startedAt:frame.now,until:frame.now+3600});",
                "knocked.set(ids[i],{startedAt:frame.now,until:frame.now+3600});observeKO(ids[i],frame.now);",
            ),
            (
                "    for(const [id,ko] of knocked)if(ko.until<=now)notes.push(endKnockout(id,now,'completed-knockout-rest'));",
                "    // Recovery must change HP or be paid by successful first aid.",
            ),
            (
                "  const deathRoll=(i,n)=>",
                """  if(day.party[0].p.cls==='Wizard')day.party[0].canReadOnRoad=()=>held('spellbook')==='wizard';
  const knife=()=>held('Dagger')==='rogue'||dropped.has('Dagger');
  const handWeapon=()=>knife()?'Dagger':'Rapier';
  const swordDie=()=>knife()?4:8;
  const deathRoll=(i,n)=>""",
            ),
            (
                "    knockout:id=>knocked.has(id),",
                """    collapseTimes:()=>ids.map(id=>knocked.get(id)?.startedAt??null),
    unclaimed(){dropped.clear();},
    raiders(actual){
      const team=road.filter(r=>actual.includes(r.id));
      need(team.length===actual.length,'disappeared band');
      return team.map(r=>{
        need(!r.escaped&&r.zone==='junction'&&r.e.hp>0,'absent raider');
        r.escaped=true;r.zone='trail';r.band=true;r.e.sceneDeparted=true;
        return [r.id,r.e.hp];
      });
    },
    knockout:id=>knocked.has(id),""",
            ),
        ],
    )
    # Retain the printed weapon in the profile. New knives have distinct
    # custody tokens, d4 damage and a new check on pickup after falling.
    turns = files[TURNS].decode()
    i = turns.index("  function pcTurn(")
    end = turns.index("  function open(which,zone")
    body = turns[i:end]
    adjusted = (
        body.replace("'Rapier'", "handWeapon()")
        .replace("melee?8:6", "melee?swordDie():6")
        .replace("blade?8:4", "blade?swordDie():4")
        .replace("kind===handWeapon()?8:6", "kind===handWeapon()?swordDie():6")
        .replace("melee?sub?4:8:6", "melee?sub?4:swordDie():6")
        .replace(
            "attack(handWeapon(),p.stat[1]+p.pb,8,",
            "attack(handWeapon(),p.stat[1]+p.pb,swordDie(),",
        )
    )
    change(files, TURNS, [(body, adjusted)])
    import re

    txt = files[TURNS].decode()
    txt = re.sub(
        "entityId:(rogueWeapon|subWeapon|weapon|name|kind|item),fromHolder:",
        r"entityId:resolveId(\1),fromHolder:",
        txt,
    )
    files[TURNS] = txt.encode()
    change(
        files,
        TURNS,
        [
            (
                "export const ref=k=>data.refs[k].ref;",
                "export const ref=k=>k==='Dagger'?'5etools-src/data/items-base.json#/baseitem/49':data.refs[k].ref;",
            )
        ],
    )


def queries(work):
    d = {k: [] for k in town.SLOTS}
    for k, side, x in town.rows(work):
        if not x["won"]:
            d[k].append(town.question(side, x["q"]))
    return d


def run(work, out, n, limit):
    dest = work / out
    codes = town.edition(work / "together", dest, patch)
    for k, qs in queries(work).items():
        if limit:
            qs = qs[:limit]
        asks = [dict(q, refit=stance(a)) for q in qs for a in BAGS]
        for phase in ("aid", "faces"):
            tag = phase + "-" + k
            if not asks:
                break
            done = town.launch(dest, dest, tag, codes[tag], asks, n)
            if phase == "aid":
                asks = town.extra(done)


if __name__ == "__main__":
    run(Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
