"""A fruitless inspection gives no instruction to roll again."""

import sys
from pathlib import Path

from . import road_edition as ed
from . import road_rejoin, road_search
from . import road_surface as surf
from . import road_trials as trials
from .continuity_edition import opened, seal
from .convoy_edition import change

SCRIPT = "limits"


def install(files):
    change(
        files,
        ed.TURNS,
        [
            (
                "if(q.passed){doors.get('d33-secret').revealed=true;k.search.add('d33-secret');}return q;",
                """if(q.passed){doors.get('d33-secret').revealed=true;k.search.add('d33-secret');}
       else abandon(r,'blank-wall');return q;""",
            ),
            (
                "if(!k.search.has('pit'))list.push",
                "if(!k.search.has('inspected-floor'))list.push",
            ),
            (
                "if(q.passed)k.search.add('pit');return",
                "k.search.add('inspected-floor');if(q.passed)k.search.add('pit');return",
            ),
            (
                "if(q.passed){mapUnveiled=true;k.search.add('cask');}return",
                "if(q.passed){mapUnveiled=true;k.search.add('cask');}else abandon(r,'nothing-unusual');return",
            ),
            (
                " function mapAction(r,choice,budget){",
                """ function abandon(r,why){
   r.unproductive=why;orders[r.id].goal='return';
   note({action:'end-search',id:r.id,point:r.xy,why});
 }
 function mapAction(r,choice,budget){""",
            ),
            (
                "    else if(r.node==='camp'){if(access){",
                """    else if(r.node==='camp'){
      if(r.unproductive){
        note({action:'returned-empty',id:r.id,point:r.xy,why:r.unproductive});
        orders[r.id].goal='hold';r.arrivedEmpty=clock();
        return true;
      }
      if(access){""",
            ),
            (
                "    if(mapReceipt&&status().forces.every",
                """    if(pcs.some(p=>p.arrivedEmpty)&&status().forces.every(f=>f.halted||f.passed.length)){
      stopReason='empty-handed-at-camp';return true;
    }
    if(mapReceipt&&status().forces.every""",
            ),
        ],
    )


def build(root, parent):
    files = opened(parent)
    surf.install(files)
    install(files)
    change(
        files,
        ed.TURNS,
        [
            (
                "  if(relay.turn(r,v,budget)||relief(r,v,budget))return true;",
                "  if(placement==='legacy'&&(relay.turn(r,v,budget)||relief(r,v,budget)))return true;",
            )
        ],
    )
    return seal(root / "units", files)


def subjects():
    for old in trials.originals():
        q = old["q"]
        for mode in (
            ["legacy", "surface"] if not old["summary"]["receipt"] else ["surface"]
        ):
            yield trials.fresh(q, "briefed" if "map" in q else "unknown") | {
                "terrain": mode
            }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    parent = road_search.build(
        root, road_rejoin.build(root, ed.program(root, ed.source(root)))
    )
    code = build(root, parent)
    cases = sorted(
        subjects(), key=lambda s: (s["terrain"] != "legacy", s["q"]["seed"] % 10 != 4)
    )
    trials.execute(root, int(sys.argv[2]), code, SCRIPT, "limited", cases)
