"""Stage the Chapter 1 live captive branch on top of the sealed two-ruler road."""

import json
from pathlib import Path

from strength.storage import ROOT

from . import well_grid as grid
from .chain_catalog import read, require
from .continuity_edition import install, opened, seal
from .validation import digest, encode

HERE = Path(__file__).parent
DAY = grid.source.CHAPTER
ROOM = grid.SCENE
BIND = "adventure/ambush-binding.json"
RULES = {
    "blade": ("items-base.json", "/baseitem/169"),
    "cord": ("variantrules.json", "/variantrule/19"),
    "KO": ("variantrules.json", "/variantrule/142"),
    "unarmed": ("variantrules.json", "/variantrule/225"),
    "improvised": ("variantrules.json", "/variantrule/134"),
    "hostile": ("variantrules.json", "/variantrule/129"),
    "rest": ("variantrules.json", "/variantrule/195"),
    "propose": ("actions.json", "/action/27"),
    "assist": ("actions.json", "/action/21"),
    "search": ("actions.json", "/action/37"),
    "Guidance": ("spells/spells-xphb.json", "/spell/171"),
    "goblin": ("bestiary/bestiary-mm.json", "/monster/196"),
    "general": ("book/book-xphb.json", "/bookData/0/data/1/entries/7/entries/3"),
    "strike": ("book/book-xphb.json", "/bookData/0/data/1/entries/17/entries/9/entries/3/entries/1"),
}
for key, section in {
    "road": "4/entries/8/entries/1",
    "horses": "4/entries/4",
    "flight": "4/entries/7",
    "report": "5",
    "trail": "6",
}.items():
    RULES[key] = ("adventure/adventure-pabtso.json", "/adventureData/0/data/1/entries/6/entries/" + section)


def sources():
    return {
        "captive-" + k: {"ref": f"5etools-src/data/{file}#{where}", "sha256": digest(read(file, where))}
        for k, (file, where) in RULES.items()
    }


def include(name):
    return (HERE / f"captive_{name}.js.inc").read_text()


def build(work, parent):
    require(not work.resolve().is_relative_to(ROOT.resolve()), "external only")
    work.mkdir(exist_ok=True)
    files = opened(parent)
    data = json.loads(files[BIND])
    refs = sources()
    require(refs == json.loads((HERE / "captive_sources.json").read_text()), "source update")
    data["refs"].update(refs)
    files[BIND] = encode(data)
    files["adventure/captive_rules.mjs"] = (HERE / "captive_rules.mjs").read_bytes()
    files[ROOM] = b"import {settings,mercy,tactic} from './captive_rules.mjs';\n" + files[ROOM]
    files[DAY] = b"import {ask} from './captive_rules.mjs';\n" + files[DAY]
    lines = [
        ("    relocated(to,movers){", "    relocated(to,movers){\n      custody.relocate(to,movers);"),
        (
            "    return [...men,...soldiers];",
            """    if(current==='road'&&prisoner)men.push({id:prisoner.id,xy:prisoner.xy,rough:player});
    return [...men,...soldiers];""",
        ),
        ("active:e.hp>0&&!row.escaped", "active:e.hp>0&&!row.escaped&&!row.out"),
        (
            "const active=()=>local().filter(r=>r.e.hp>0&&!r.escaped);",
            "const active=()=>local().filter(r=>r.e.hp>0&&!r.escaped&&!r.out);",
        ),
        (
            "r.reaction=true;if(e.hp<=0||r.escaped)return true;",
            "if(r.out)return true;r.reaction=true;if(e.hp<=0||r.escaped)return true;",
        ),
        ("if(current==='road'&&active().length===1){", "if(current==='road'&&retreat(r,round)){"),
        ("  function damage(t,amount)", include("attack") + "  function damage(t,amount)"),
        (
            "    const range=distance(pc[i],t.xy),edge=",
            include("choice") + "    const range=distance(pc[i],t.xy),edge=",
        ),
        (
            "damage:h?damage(t,castRoll(name+'-harm',t.id).sum(h,melee?8:6)+p.stat[1]+(sneak?castRoll('sneak',t.id).sum(h,6):0)):null",
            "damage:h?finishHit(t,castRoll(name+'-harm',t.id).sum(h,melee?8:6)+p.stat[1]+(sneak?castRoll('sneak',t.id).sum(h,6):0),i,name):null",
        ),
        ("    frontLog:()=>frontLog,", "    custody,frontLog:()=>frontLog,"),
    ]
    if b"function referenceWeapon" in files[ROOM]:
        lines.append(
            (
                "damage:roll?damage(t,castRoll('Ref '+label+'-harm',t.id).sum(roll,melee?4:6)+p.stat[1]):null",
                "damage:roll?finishHit(t,castRoll('Ref '+label+'-harm',t.id).sum(roll,melee?4:6)+p.stat[1],i,'Ref '+label):null",
            )
        )
    install(files, ROOM, lines)
    install(
        files,
        DAY,
        [
            (
                "family=name==='Light'?'cantrip':'slot'",
                "family=['Light','Guidance'].includes(name)?'cantrip':'slot'",
            ),
            (
                "  function world(id,k,resolve,onApply,observes=[]){",
                include("talk") + include("trail") + "  function world(id,k,resolve,onApply,observes=[]){",
            ),
            ("player:Object.freeze({ids,now:", "player:Object.freeze({processCaptive,ids,now:"),
            ("    // Sending real drivers", "    p.processCaptive('guard');\n    // Sending real drivers"),
            ("    retrieve(!rest);", "    p.processCaptive('talk');\n    retrieve(!rest);"),
            (
                "    if(!go('threshold')||!act('light')",
                """    if(!p.processCaptive('depart'))return stop('no-tool');
    if(p.wild){
      for(const z of ['snare','pit']){
        if(!go(z)||!p.processCaptive(z)||!recoverParty())return stop('trail-open');
      }
      if(!p.processCaptive('exit'))return stop('pit-open');
    }
    if(!go('threshold')||!p.processCaptive('threshold')||!act('light')""",
            ),
            ("{processCaptive,ids,now:", "{processCaptive,wild,ids,now:"),
            (
                "  const loans=[],kits=new Map();",
                """  const loans=[],kits=new Map();
  if(deal.captive.path!=='clear')for(let k=1;k<=4;k++)
    entities.push({id:'field-road-goblin-'+k,kind:'item',holder:'road-goblin-'+k});""",
            ),
            (
                "  const edges=[['h6'",
                "  const edges=[['junction','snare',2640],['snare','pit',2640],['pit','threshold',21120],['h6'",
            ),
            (
                "    if(z==='approach')return",
                """    if(wild&&legs.has(z)&&tracked&&!npc.status().h6.started){
      const road=journal();
      if(z==='snare'&&(!road.snare||road.snare.outcome==='caught'&&!road.released))return [];
      if(z==='pit'&&(!road.pit||road.pit.outcome==='fall'&&!road.climb))return [];
      return [{to:legs.get(z)}];
    }
    if(z==='approach')return""",
            ),
            ("route:'escorted-cleared-trail'", "route:wild?'path-uncleared':'escorted-cleared-trail'"),
            (
                "condition:'当地人已清通小路陷阱与 H1–H5。",
                "condition:(wild?'当地人已清通 H1–H5。':'当地人已清通小路陷阱与 H1–H5。')+'",
            ),
            (
                "    const legs=to==='h6'?",
                """    if(guideAlong(from,to)){
      const who=journal().capture.target;
      need(at(who)===from&&npc.status().enemies.some(e=>e.id===who&&e.alive&&!e.escaped),'guide unavailable');
      roster.push(who);
    }
    const legs=to==='h6'?""",
            ),
            (
                "const seconds=to==='village'?4*H:feet===5*5280?6000:",
                "const seconds=to==='village'?4*H:feet===2640?600:feet===21120?4800:feet===5*5280?6000:",
            ),
            (
                "if(payload.to){npc.relocated(payload.to,travel.roster);",
                """if(payload.to){
        if(wild&&legs.get(travel.from)===payload.to)
          (journal().legs??=[]).push({to:payload.to,at:ctx.now,roster:travel.roster,seconds:travel.seconds});
        npc.relocated(payload.to,travel.roster);""",
            ),
        ],
    )
    install(
        files,
        grid.source.HARNESS,
        [
            (
                "  return {front,combat,addressed:receipt()",
                include("receipt") + "  return {checkpoint,front,combat,addressed:receipt()",
            ),
        ],
    )
    return seal(work, files)
