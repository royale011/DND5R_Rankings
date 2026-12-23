"""Hold the first barrel investigation die fixed when Guidance costs a new turn."""

import sys
from pathlib import Path

from . import road_detail, road_focus, road_outing, road_trials
from . import road_edition as ed
from .continuity_edition import opened, seal
from .convoy_edition import change


def build(root, p):
    files = opened(p)
    change(
        files,
        ed.TURNS,
        [
            (
                " const medical=[];",
                """ const medical=[];
 // The draw belongs to the referee. The actor never sees it during setup.
 const storedStudy=new Map();""",
            ),
            (
                "const after=r.actor.con;",
                """const after=r.actor.con;
          if(before==='Hex'){
            need(!storedStudy.has(r.id),'duplicate first study');
            storedStudy.set(r.id,{at:clock(),die:day.rd[r.pc].die(20)});
          }""",
            ),
            (
                "const q=check(r,'Investigation',15);",
                """const q=check(r,'Investigation',15);
      const saved=storedStudy.get(r.id);
      if(saved){
        need(q.faces.length===1&&clock()===saved.at+6,'unexpected intervention before Study');
        // The discarded position is still consumed so the d4 and every
        // other check retain the draws of the time-based comparison.
        q.pairedAt=saved.at;q.discarded=q.face;
        q.faces=[saved.die];q.face=saved.die;
        q.total=Math.max(q.floor,q.face)+q.modifier-2*q.exhaustion;q.passed=q.total>=q.dc;
        storedStudy.delete(r.id);
      }""",
            ),
        ],
    )
    return seal(root / "units", files)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    parent = road_focus.build(root, road_outing.build(root, road_detail.plan(root)))
    code = build(root, parent)
    road_trials.execute(
        root, int(sys.argv[2]), code, "field", "matched", road_focus.subjects()
    )
