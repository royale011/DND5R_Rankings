"""Compare a new initiative draw with two marching orders only out of combat."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import branch_return as timing
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record

f = timing.road.f
MODES = ("march", "recovering-last")


def bind(home, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external results only")
    dst = out / "programs"
    dst.mkdir(exist_ok=True, parents=True)
    codes = {}
    for tag, h in timing.road.anchor(home).items():
        files = opened(home / "pool" / "programs" / h)
        f.change(
            files,
            "adventure/ambush_turns.mjs",
            [
                (
                    "    const head=pcOrder[0];",
                    """    // A return after the earlier casualty is safe from the dispatched
    // snake and relay attacks. Do not infer that *another* area is safe.
    const quietRoad=!!earlier&&!snake.e.hp&&(!lookout.e.hp||priorWater||!giver);
    if(earlier)need(quietRoad,'combat needs fresh initiative');
    if(quietRoad&&deal.walkBack==='recovering-last'){
      const down=earlier.people.map((a,i)=>!a.hp&&a.stable?i:null).filter(i=>i!==null);
      need(down.length===1,'different rescue');
      pcOrder.push(...pcOrder.splice(pcOrder.indexOf(down[0]),1));
    }
    const head=pcOrder[0];""",
                ),
                (
                    "    const d=(size,...key)=>face(deal.seed,size,'west',...key);",
                    """    if(quietRoad)incoming.returnOrder=pcOrder.map(i=>ids[i]);
    const d=(size,...key)=>face(deal.seed,size,'west',...key);""",
                ),
                (
                    "dispatch:{deathRoll,sceneInitiative:true,finished:order,onTurn:go,enemyAction:opposition,",
                    "dispatch:{deathRoll,sceneInitiative:true,travelOrder:quietRoad?pcOrder:null,finished:order,onTurn:go,enemyAction:opposition,",
                ),
                (
                    "        const foe=kind==='enemy';\n          const id=foe?actors[i].id:ids[i];",
                    "        need(!quietRoad,'rolled initiative outside combat');const foe=kind==='enemy';\n          const id=foe?actors[i].id:ids[i];",
                ),
            ],
        )
        f.change(
            files,
            "runtime/standard/tier-adventure-days/trial/combat.mjs",
            [
                (
                    "    const p=day.party[i].p,rng=day.rd[i];const roll=o.denInit?",
                    """    if(o.travelOrder){
      if(!commonClock||!o.sceneInitiative||o.travelOrder.length!==o.ids.length||
          !o.travelOrder.includes(i))throw Error('invalid march');
      initiatives.set(i,0);continue;
    }
    const p=day.party[i].p,rng=day.rd[i];const roll=o.denInit?""",
                ),
                (
                    "      const e=foes[i];if(first){",
                    "      const e=foes[i];if(first&&!o.travelOrder){",
                ),
                (
                    "    order.sort((a,b)=>b[1]-a[1]||a[0]-b[0]);",
                    """    if(o.travelOrder){
      const place=i=>i>=16?i:o.travelOrder.indexOf(i);
      order.sort((a,b)=>place(a[0])-place(b[0]));
    }else order.sort((a,b)=>b[1]-a[1]||a[0]-b[0]);""",
                ),
            ],
        )
        codes[tag] = seal(dst, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(codes == load(out, "links"), "different approach")
    return codes


def run(home, work, n):
    require(1 <= n <= 16, "limits")
    out = work / "march"
    codes = bind(home, out)
    for k, records in timing.targets(home, work):
        qs = [dict(x["q"], walkBack=mode) for x in records for mode in MODES]
        timing.replay.launch(out, k, codes[k], qs, n)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
