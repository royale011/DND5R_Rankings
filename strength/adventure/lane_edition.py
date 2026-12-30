"""A sealed child for H8 movement. Do not alter earlier den, light, clock or agreements."""

import json
from pathlib import Path

from strength.storage import ROOT

from . import shaft_edition as parent
from . import shaft_results
from .chain_catalog import read, require
from .continuity_edition import install, opened, seal
from .validation import digest, encode

HERE = Path(__file__).parent
ROOM = parent.ARENA
BIND = "adventure/ambush-binding.json"
RULES = {
    "oa": ("actions.json", "/action/31"),
    "reaction": ("variantrules.json", "/variantrule/180"),
    "reach": ("variantrules.json", "/variantrule/179"),
    "disengage": ("actions.json", "/action/9"),
    "dash": ("actions.json", "/action/6"),
    "cunning": ("class/class-rogue.json", "/classFeature/27"),
    "sneak": ("class/class-rogue.json", "/classFeature/24"),
    "unarmed": ("variantrules.json", "/variantrule/225"),
    "cross": ("book/book-xphb.json", "/bookData/0/data/1/entries/16/entries/3/entries/9"),
    "portions": ("book/book-xphb.json", "/bookData/0/data/1/entries/16/entries/3/entries/6"),
    "prone": ("conditionsdiseases.json", "/condition/23"),
}


def sources():
    return {
        k: {"ref": f"5etools-src/data/{f}#{p}", "sha256": digest(read(f, p))} for k, (f, p) in RULES.items()
    }


def ancestors(work):
    meta = shaft_results.public()
    return {
        "main": work / "trigger" / meta["reaction"]["main"],
        "order": work / "trigger" / meta["reaction"]["offshoot"],
        **{k: work / "refs" / v for k, v in meta["refs"].items()},
        **{"order" + k: work / "offshoot" / meta["orders"][k] for k in meta["refs"]},
    }


def build(work, base):
    require(not work.resolve().is_relative_to(ROOT.resolve()), "external work")
    refs = sources()
    require(refs == json.loads((HERE / "lane_sources.json").read_text()), "unreviewed opportunity rules")
    work.mkdir(exist_ok=True)
    files = opened(base)
    bind = json.loads(files[BIND])
    bind["refs"].update(refs)
    files[BIND] = encode(bind)
    files["adventure/lane_rules.mjs"] = (HERE / "lane_rules.mjs").read_bytes()
    files[ROOM] = (
        b"import {budget,chooseCell,lanePlan,payment,threatens} from './lane_rules.mjs';\n" + files[ROOM]
    )
    caster = b"function protect(a,id,spell)" in files[ROOM]
    # Classless control needs no spell authority.
    if caster:
        install(
            files,
            ROOM,
            [
                ("offTurn:spell==='Shield'", "offTurn:spell==='Shield'&&!a.special.onTurn"),
                ("spell==='Shield'?previous:true", "spell==='Shield'&&!a.special.onTurn?previous:true"),
                (
                    "area:current,sourceRef:ref('react-'+spell)",
                    "area:current,selfTurn:!!a.special.onTurn,sourceRef:ref('react-'+spell)",
                ),
            ],
        )
        install(
            files,
            "adventure/native_payments.mjs",
            [
                (
                    "const offTurn=reacting&&spell==='Shield';",
                    "const offTurn=reacting&&spell==='Shield'&&!a.special.onTurn;",
                ),
                (
                    "if(c.spell==='Shield')a.slotTurn=priorSlot;",
                    "if(c.spell==='Shield'&&!a.special.onTurn)a.slotTurn=priorSlot;",
                ),
            ],
        )
    install(
        files,
        "adventure/crag_terms.mjs",
        [
            (
                "const choose=plans=>plans.sort",
                "const choose=plans=>typeof preferred==='function'?preferred(plans):plans.sort",
            )
        ],
    )
    kit = (HERE / "lane_combat.js.inc").read_text()
    if not caster:
        start = kit.index("      if(i===0&&a.p.cls==='Wizard'")
        kit = kit[:start] + kit[kit.index("      const factor=", start) :]
    install(
        files,
        ROOM,
        [
            (
                "    function advance(r,to,budget,reach=5){",
                kit + "    function advance(r,to,budget,reach=5){",
            ),
            (
                "        r.xy=step.p;\n        let burn=0;",
                """        const path=[before];
        let actual=0,phase=0;
        for(const tile of step.path.slice(1)){
          answerParty(r,r.xy,tile);
          if(r.e.hp<=0)break;
          actual+=measure(deal.grid,r.xy,tile,phase);
          phase+=diagonal(r.xy,tile);r.xy=tile;path.push(tile);
        }
        step.used=actual;step.path=path;step.p=r.xy;
        let burn=0;""",
            ),
            ("        witness('inner-move',", "        if(step.used)witness('inner-move',"),
            (
                "      const pace=r.e.m.speed-",
                """      r.reaction=true;
      witness('reaction-ready',{id:r.id});
      const pace=r.e.m.speed-""",
            ),
            (
                "      let dashed=false;",
                """      let dashed=false,usedDash=false,walk=0,climbFeet=0,standFeet=0,phase=0,withdrew=false;
      if(i===0)shieldOn=false;
      witness('own-movement',{id,speed:p.speed,position:arrived.has(id)?pc[i]:null});""",
            ),
            (
                "const step=deployment(area,deal.grid,summit,pc[i],blocked()",
                "const step=deployment(area,deal.grid,summit,plans=>rankEntry(plans,id,rd),blocked()",
            ),
            (
                "        pc[i]=step.path.at(-1);b.depth=0;\n        arrived.add(id);\n        witness('emerge',{id,stage,position:pc[i],path:step.path,feet,speed:p.speed,prior,dashed,debt,rise});",
                """        const pay=deal.arrival==='watch'?payment({risks:step.risks,cunning:i===3&&day.lv>=2,bonus:a.bonus,
              main:!dashed,allowMain:true,allowRisk:true}):'move';
        withdrew=leave(i,pay,'entry');
        const planned=feet;usedDash=feet+rise>p.speed;
        climbFeet=debt;standFeet=rise;
        pc[i]=summit;b.depth=0;arrived.add(id);
        const path=[summit];
        witness('at-lip',{id,planned,pay,position:pc[i],selection:step.selection,path:step.path,risks:step.risks});
        for(const to of step.path.slice(1)){
          if(!dangerStep(i,pc[i],to,withdrew,'entry'))break;
          walk+=measure(deal.grid,pc[i],to,phase);phase+=diagonal(pc[i],to);pc[i]=to;path.push(to);
        }
        witness('emerge',{id,stage,position:pc[i],path,feet:debt+walk,planned,speed:p.speed,prior,dashed,debt,rise});
        if(!able(a)||prone.has(id))return true;""",
            ),
            (
                """      if(i===0)shieldOn=false;
      if(prone.delete(id))witness('stand',{id,feet:Math.floor(p.speed/2)});""",
                """      if(prone.delete(id)){standFeet=p.speed/2;witness('stand',{id,feet:standFeet});}
      const ledger={...budget({speed:p.speed,climb:climbFeet,walk,stand:standFeet,dash:usedDash}),
        phase,withdrawn:withdrew,main:frame.used.has('main')};
      clearMouth(i,rd,ledger);
      if(!able(a)||prone.has(id))return true;""",
            ),
            ("      if(dashed)return true;", "      if(ledger.main)return true;"),
            (
                "      const options=activeEnemies();",
                "      const options=activeEnemies().filter(t=>lit(t.xy));",
            ),
            (
                "const startInfo={watch:",
                "const startInfo={lane:deal.lane,arrival:deal.arrival,signals:[...atReveal],light:shaftState.kind,watch:",
            ),
        ],
    )
    install(
        files,
        ROOM,
        [
            (
                "      after(){\n        for(const n of trackLife(frame.now))",
                """      after(){
        const j=frame.boundary.index;
        if(frame.boundary.kind==='turn'&&j>=0&&j<4&&arrived.has(ids[j])&&
          !day.party[j].dead&&units(j).some(p=>distCell(p,pc[j])===0)){
          prone.add(ids[j]);witness('crowded',{id:ids[j],at:pc[j]});
        }
        for(const n of trackLife(frame.now))""",
            )
        ],
    )
    return seal(work, files)
