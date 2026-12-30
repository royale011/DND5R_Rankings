"""Conditional ruling only. Try touching the reported image, never a second Study."""

import sys
from pathlib import Path

from . import road_clear, road_detail, road_outing, road_rejoin, road_search, road_team
from . import road_edition as ed
from . import road_trials as trials
from .continuity_edition import opened, seal
from .convoy_edition import change


def build(root, old):
    files = opened(old)
    change(
        files,
        ed.TURNS,
        [
            (
                "if(!k.search.has('cask'))list.push({kind:'study-barrel'",
                """if(r.verifyByContact)list.push({kind:'probe-image',label:'按同伴亲见的线索试着拨动破损处'});
   else if(!k.search.has('cask'))list.push({kind:'study-barrel'""",
            ),
            (
                "}else abandon(r,'nothing-unusual');return",
                """}else if(r.directions&&r.directions.from==='rogue'&&spellReady(r.pc,'Mage Hand')){
         r.verifyByContact=true;
      }else abandon(r,'nothing-unusual');return""",
            ),
            (
                "  if(choice.kind==='hand-open'&&r.id==='rogue'){",
                """  if(choice.kind==='probe-image'){
   r.verifyByContact=false;
   // The caller knows of a visible broken barrel. Verify the observed point
   // before paying. Do not target the concealed item or use the invisible contents.
   const point=geometry.points.cask;
   const image={xy:point,width:1,bodyWidth:1,height:1,area:'treasure'};
   if(!r.directions||r.area!=='treasure'||!visible(r,image)||distance(r.xy,point)>30+EPS||
      !structuralSight(r,image)||!spellReady(r.pc,'Mage Hand')){
     abandon(r,'no reachable image');return false;
   }
   const rank=cast(r,'Mage Hand');
   if(rank===null){abandon(r,'no hand');return false;}
   own(r,'Mage Hand',ref('Mage Hand'),()=>{
     effects.add('Mage Hand',r,clock()+60,{point:[...point]});
     // This is the explicit table variant: watching an attempted manipulation
     // pass through the image reveals the container to the observer only.
     k.search.add('cask');
     return {rank,interaction:'probe apparent barrel',from:r.xy,atImage:point,
        feet:distance(r.xy,point),source:r.directions,observer:r.id,
        opened:mapOpened,holder:stock.inventory.inspect('d33-rift-map').holder,until:clock()+60};
   });
   return true;
  }
  if(choice.kind==='hand-open'&&r.id==='rogue'){""",
            ),
        ],
    )
    return seal(root / "units", files)


def subjects(kind):
    if kind == "probe":
        for s in road_outing.subjects("field"):
            yield s
    else:
        for s in road_team.subjects():
            if s["guidance"] == "use":
                yield s


def plan(root, kind):
    if kind == "probe":
        base = road_outing.build(root, road_detail.plan(root))
    else:
        parent = road_search.build(
            root, road_rejoin.build(root, ed.program(root, ed.source(root)))
        )
        base = road_clear.build(root, road_team.build(root, parent))
    return build(root, base)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    kind = sys.argv[3]
    if kind not in ("probe", "touch"):
        raise ValueError(kind)
    trials.execute(
        root,
        int(sys.argv[2]),
        plan(root, kind),
        "field" if kind == "probe" else "team",
        kind,
        subjects(kind),
    )
