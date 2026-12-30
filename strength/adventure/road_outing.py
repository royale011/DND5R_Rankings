"""Count time spent on each actual level. Both approaches keep the same departure clock."""

import sys
from pathlib import Path

from . import road_detail
from . import road_edition as ed
from . import road_trials as trials
from .continuity_edition import opened, seal
from .convoy_edition import change

HERE = Path(__file__).parent


def build(root, parent):
    files = opened(parent)
    files["adventure/road_time.mjs"] = (HERE / "road_time.mjs").read_bytes()
    text = files[ed.TURNS].decode()
    first = text.index(" function sourceRandom(){")
    last = text.index(" function npcTurn(", first)
    change(
        files,
        ed.TURNS,
        [
            (
                "import {readFileSync}",
                "import {exposure} from './road_time.mjs';\nimport {readFileSync}",
            ),
            (
                text[first:last],
                """ const visit=exposure();
 function sourceRandom(){
   const zones=pcs.filter(p=>p.xy[2]<0||!['outside','camp'].includes(p.area)).map(p=>p.xy[2]<0?'lower':'upper');
   visit.tick(clock(),zones,(zone,hour)=>{
     const face=day.r.die(zone==='upper'?6:12);
     note({action:'source-random-encounter-check',zone,face,hour,sourceRef:ref(zone==='upper'?'Upper Works: General Features':'Dungeon Level: General Features')});
     if(face===1)missing('Source patrol due on '+zone+' level, actual occupants and route required');
   });
 }
""",
            ),
            ("medical,contactLog,", "medical,contactLog,visit,"),
            (
                "  if(tandem.lead(r,v,budget)||tandem.move(r,v,budget))return true;",
                """  if(r.id==='rogue'&&r.delegate&&r.area==='camp'&&v.order.goal==='explore'&&
     !stock.inventory.forActor(r.id).read().freeHand&&stock.inventory.inspect('rogue-rapier')?.held){
    if(!item(r,'stow','rogue-rapier')||!stock.inventory.forActor(r.id).read().freeHand)missing('The scout cannot clear a hand');
  }
  if(tandem.lead(r,v,budget)||tandem.move(r,v,budget))return true;""",
            ),
        ],
    )
    return seal(root / "units", files)


def wizard(root, base):
    files = opened(base)
    change(
        files,
        "adventure/road_pair.mjs",
        [
            ("const [,,hand,guide]=pcs;", "const [hand,,,guide]=pcs;"),
            (
                "if(r.node!=='junction2'){missing('No agreed second patrol')",
                "if(r.node!=='junction'){missing('No agreed second patrol')",
            ),
            ("wait='ready';hand.delegate=true;", "wait='ready';hand.delegate=false;"),
        ],
    )
    return seal(root / "units", files)


def subjects(kind):
    for q in road_detail.subjects():
        yield q | {"role": kind}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    k = sys.argv[3]
    code = build(root, road_detail.plan(root))
    if k == "magus":
        code = wizard(root, code)
    elif k != "field":
        raise ValueError("unknown team")
    trials.execute(root, int(sys.argv[2]), code, k, k, subjects(k))
