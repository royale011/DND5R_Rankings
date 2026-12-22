"""Build two independent controls from verified editions; never edit a signed parent."""

import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import controlled_rules
from . import frontier_town as town
from . import fungi_focus as cave
from .chain_catalog import read, require
from .continuity_edition import install, opened, seal
from .seagrow_blackout_report import PATHS
from .validation import encode, verify_bundle

HERE = Path(__file__).parent
FOLDER = "adventure/"
SPELLS = {"Shield": 304, "Magic Missile": 220, "Ray of Frost": 283}


def payments(files):
    # Mirror the existing off-turn rule without accepting untriggered reactions.
    for key in ("slot_policy.mjs", "slot_reaction.mjs", "draw_scopes.mjs"):
        files[FOLDER + key] = (HERE / key).read_bytes()
    files[FOLDER + "controlled-trigger.mjs"] = controlled_rules.HOOK
    p = FOLDER + "native_payments.mjs"
    battle = FOLDER + "party_battle.mjs"
    for f in (p, battle):
        files[f] = (
            b"import {allowsReaction} from './controlled-trigger.mjs';\n" + files[f]
        )
    install(
        files,
        p,
        [
            (
                "      if(!unit){",
                """      const reacting=base.unit==='reaction'&&base.number===1&&route==='slot'&&spell==='Shield'&&allowsReaction(a,spell);
      const offTurn=reacting&&!a.special.onTurn;
      if(!unit&&!reacting){""",
            ),
            (
                "const duration=base.number*unit+extraSeconds;",
                "const duration=reacting?0:base.number*unit+extraSeconds;",
            ),
            (
                "const channel=cast.timing",
                "const channel=reacting?'reaction':cast.timing",
            ),
            (
                "ritual:route==='ritual',material:true",
                "ritual:route==='ritual',material:true,offTurn",
            ),
            (
                "      if(!a.pay(c.spell,[c.route,c.rank]))return false;",
                """      const previous=a.slotTurn;
      if(c.channel==='reaction'&&!allowsReaction(a,c.spell))return false;
      if(!a.pay(c.spell,[c.route,c.rank]))return false;
      if(c.channel==='reaction'){
        a.react=false;
        if(!a.special.onTurn)a.slotTurn=previous;
      }""",
            ),
        ],
    )
    install(
        files,
        battle,
        [
            (
                "      if(q.cost.duration!==6){",
                """      const instant=q.cost.channel==='reaction'&&q.cost.duration===0&&allowsReaction(a,spell);
      if(!instant&&q.cost.duration!==6){""",
            )
        ],
    )
    packet = json.loads(files["packet.json"])
    for key, hero in packet["selections"].items():
        if not key.startswith("Wizard:"):
            continue
        for name, i in SPELLS.items():
            src = hero["access"]["prints"][name]["sourceRef"]
            path = "spells/spells-xphb.json"
            require(
                src["path"] == "5etools-src/data/" + path
                and src["pointer"] == f"/spell/{i}"
                and read(path, src["pointer"])["name"] == name,
                "different print",
            )


def seagrow(files):
    p = FOLDER + "fungi_turns.mjs"
    files[p] = b"""import {resourceDecisions} from './slot_reaction.mjs';
import {attach,windowOf,scoped,ledger} from './draw_scopes.mjs';
""" + files[p]
    install(
        files,
        p,
        [
            (
                "  let frame=null,projected=null,started=false,",
                """  const allocation=resourceDecisions();
  let frame=null,projected=null,started=false,""",
            ),
            (
                "    started=true;",
                """    attach(day,'1B',true,process.env.DRAW_CHECK==='discard');
    started=true;""",
            ),
            (
                "        projected=structuredClone(positions);",
                """        allocation.before(boundary);
        windowOf(day,boundary.kind,boundary.round,boundary.index??'-');
        projected=structuredClone(positions);""",
            ),
            (
                "  return Object.freeze({position,delay:",
                "  return Object.freeze({costs:allocation.ledger,words:()=>ledger(day),position,delay:",
            ),
            (
                "const a=day.party[t.i],face=die(20,0),bonus=drake?4:3,ac=a.p.ac;",
                "const a=day.party[t.i],face=die(20,0),bonus=drake?4:3;",
            ),
            (
                "          const hit=final===20||final!==1&&final+bonus>=ac,",
                """          const ac=allocation.adjust(a,t.id,r.id,final,bonus,a.p.ac,frame.boundary,frame.now);
          const hit=final===20||final!==1&&final+bonus>=ac,""",
            ),
            (
                "    const id=ids[i],a=day.party[i],p=a.p,die=day.rd[i],name=d.spell;",
                """    const id=ids[i],a=day.party[i],p=a.p;
    let name=d.spell;
"""
                + (HERE / "slot_cave.js.inc").read_text()
                + """
    const die=scoped(day,day.rd[i],'player',i,name,d.target);""",
            ),
            (
                "die=day.rd[i],t=active().find(r=>r.id===d.target),name=d.item;",
                "die=scoped(day,day.rd[i],'player',i,d.item,d.target),t=active().find(r=>r.id===d.target),name=d.item;",
            ),
            (
                "const id=ids[i], actor=day.party[i], die=day.rd[i];",
                "const id=ids[i], actor=day.party[i], die=scoped(day,day.rd[i],'player',i,'reference');",
            ),
            (
                "const raw=targets.length?day.r.die(8):null;",
                "const raw=targets.length?scoped(day,day.r,'burst',r.id).die(8):null;",
            ),
            (
                "const roll=save(t,2,11);",
                "const roll=save(t,2,11,()=>scoped(day,day.r,'save',r.id,t.id).die(20));",
            ),
            (
                "const roll=sacred?save(t,1,p.dc):null;",
                "const roll=sacred?save(t,1,p.dc,()=>scoped(day,day.r,'save',id,t.id).die(20)):null;",
            ),
        ],
    )


def triboar(files):
    p = FOLDER + "giants_turns.mjs"
    files[p] = b"import {resourceDecisions} from './slot_reaction.mjs';\n" + files[p]
    install(
        files,
        p,
        [
            (
                " const ids=roster.map(m=>m.id),pcs=",
                " const allocation=resourceDecisions();\n const ids=roster.map(m=>m.id),pcs=",
            ),
            (
                " return Object.freeze({actors:rows.map",
                " return Object.freeze({costs:allocation.ledger,actors:rows.map",
            ),
            (
                "            windowOf(day,boundary.kind",
                "            allocation.before(boundary);\n            windowOf(day,boundary.kind",
            ),
            (
                "  const critical=q.critical||q.hit&&t.hp===0&&distance<=5;",
                """  if(target.pc===0&&t.p.cls==='Wizard'){
    q.ac=allocation.adjust(t,target.id,r.id,q.face,w.hit,q.ac,frame.boundary,frame.now);
    q.hit=q.face===20||q.face!==1&&q.face+w.hit>=q.ac;
  }
  const critical=q.critical||q.hit&&t.hp===0&&distance<=5;""",
            ),
            (
                "const r=byId.get(id),pc=pcs[i],a=pc.actor,d=scoped(day,day.rd[i],'player',i,name,id),w=",
                "const r=byId.get(id),pc=pcs[i],a=pc.actor,w=",
            ),
            (
                "  if(w){const q=gear.equip",
                (HERE / "slot_street.js.inc").read_text()
                + "\n  const d=scoped(day,day.rd[i],'player',i,name,id);\n  if(w){const q=gear.equip",
            ),
        ],
    )


def parents(work, day):
    if day == "1B":
        origin = work / "source" / "held"
        spec = json.loads((origin / "openings.json").read_bytes())
        require(
            spec["paths"] == PATHS and spec["records"] == cave.battle.inputs(),
            "different caves",
        )
        dest = work / "bases"
        dest.mkdir(exist_ok=True)
        return {
            key: cave.edition(dest, origin / v, "compare")
            for key, v in spec["paths"].items()
        }
    require(day == "2A", "unknown chapter")
    out = {}
    for mode in town.MODES:
        for ctrl in (False, True):
            prev = town.street_return.bind(
                town.aligned.build(work / "street", "2A", mode, "aid", ctrl)
            )
            out[mode + ("-ref" if ctrl else "-party")] = town.build(prev, "party")
    return out


def build(work, day, *, historical=False):
    require(not work.resolve().is_relative_to(ROOT.resolve()), "scratch only")
    where = work / "engines" / day
    where.mkdir(exist_ok=True, parents=True)
    codes = {}
    for k, root in parents(work, day).items():
        files = opened(root)
        payments(files)
        (seagrow if day == "1B" else triboar)(files)
        if day == "2A" and not historical:
            from . import slot_excavation

            slot_excavation.bind(files)
        path = seal(where, files)
        verify_bundle(path, path.name)
        codes[k] = [root.name, path.name]
    path = where / "manifest.json"
    if not path.exists():
        path.write_bytes(encode(codes))
    require(path.read_bytes() == encode(codes), "changed runtime")
    return codes


if __name__ == "__main__":
    for day in ("1B", "2A"):
        print(day, build(Path(sys.argv[1]), day))
