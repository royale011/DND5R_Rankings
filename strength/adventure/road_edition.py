"""Build on the previous marching edition without modifying a frozen program."""

import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import formation_march, formation_report, formation_secondary
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change

HERE = Path(__file__).parent
TURNS = "adventure/steading_turns.mjs"
ENGINE = "adventure/steading.mjs"


def source(root):
    require(not root.resolve().is_relative_to(ROOT.resolve()), "external")
    base = Path(formation_secondary.prepare(root, "3A")[1])
    p = formation_march.revise(root, base)
    require(
        p.name
        == json.loads((formation_report.PUBLIC / "evidence.json").read_bytes())[
            "programs"
        ]["march"],
        "wrong dispatch",
    )
    return p


def install(files):
    files["adventure/road_camp.mjs"] = (HERE / "road_camp.mjs").read_bytes()
    change(
        files,
        ENGINE,
        [
            (
                "import {readFileSync}",
                "import {camp} from './road_camp.mjs';\nimport {readFileSync}",
            ),
            ("function prepare(){", "let answer;\n function prepare(briefing){"),
            (
                "  need(s.now<=EPOCH,",
                """  answer=camp(briefing,npc,stock,s);
  need(s.now<=EPOCH,""",
            ),
            (
                "{ids,prepare,enter,wait,now:",
                """{ids,prepare,enter,wait,knowsRoad:id=>!!answer?.knows(id),now:""",
            ),
            (
                "Object.assign(orders[id],q);",
                "need(q.watchPoint!=='junction2'||answer?.knows(id),'unverified turning');Object.assign(orders[id],q);",
            ),
            (
                "referee:{registry:npc,stock,orders}",
                "referee:{registry:npc,stock,orders,conversation:()=>structuredClone(answer.record)}",
            ),
        ],
    )
    # Keep the referee's diagnostic independent of observations and game actions.
    change(
        files,
        TURNS,
        [
            (
                " const corridor=['gateIn'",
                """ const medical=[];
 const corridor=['gateIn'""",
            ),
            (
                "  const v=view(i);let choice=chooseSteading(v);",
                """  const v=view(i);let choice=chooseSteading(v);
  if(i===1&&clock()>=9680&&clock()<9870){
    const w=pcs[0],y=v.allies.find(z=>z.id===w.id);
    medical.push([clock(),v.own.point,structuredClone(w.xy),w.actor.hp,w.actor.dead,
      y.visible,illuminated(w),creatureCover(r,w,bodies()).degree,invisible(w),v.spells.includes('Healing Word'),
      choice.kind,choice.bonus?.target??null, v.own.bonus, r.actor.slots.slice()]);
  }""",
            ),
            (
                "rows,pcs,byId,history,ground,gift,effects,doors,",
                "rows,pcs,byId,history,ground,gift,effects,doors,medical,",
            ),
        ],
    )


def program(root, p):
    files = opened(p)
    install(files)
    return seal(root / "units", files)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    print(program(root, source(root)))
