"""Two posts, same original clocks. Declare the field team before either sortie."""

import sys
from pathlib import Path

from . import road_clear, road_rejoin, road_search, road_surface, road_team
from . import road_edition as ed
from . import road_trials as trials
from .continuity_edition import opened, seal
from .convoy_edition import change

SCRIPT = "detail"


def build(root, baseline):
    files = opened(baseline)
    road_surface.install(files)
    change(
        files,
        ed.TURNS,
        [
            (
                "  if(tandem.move(r,v,budget)||relay.turn(r,v,budget)||relief(r,v,budget))return true;",
                "  if(tandem.lead(r,v,budget)||tandem.move(r,v,budget))return true;",
            ),
            (
                "r.directions&&r.area==='camp'&&distance(r.xy,[590,-900,0])<EPS;",
                """r.directions&&r.area==='camp'&&distance(r.xy,[590,-900,0])<EPS ||
        r.id==='rogue'&&r.area==='camp'&&distance(r.xy,geometry.points.camp)<EPS;""",
            ),
        ],
    )
    change(
        files,
        "adventure/road_pair.mjs",
        [
            (
                "  return {move,collect,report};",
                """  const path=['camp'];
  let phase='on watch';
  function lead(r,v,budget){
    if(r!==guide||clock()<=10230||phase==='ready')return false;
    if(v.foes.some(f=>f.visible&&!f.sleepObserved&&!f.stuporObserved))return false;
    if(phase==='on watch'){
      if(r.node!=='junction2'){missing('Scout not on the planned road');return true;}
      note({action:'agreed scout',id:r.id,from:r.xy});
      phase='back';
    }
    navigate(r,path,budget);
    if(!path.length){
      assert.ok(distance(r.xy,geometry.points.camp)<EPS);
      phase='ready';r.delegate=true;orders[r.id].goal='explore';
      note({action:'scout at base',id:r.id,point:r.xy});
    }
    return true;
  }
  return {move,collect,report,lead};""",
            )
        ],
    )
    return seal(root / "units", files)


def subjects():
    for old in trials.originals():
        q = old["q"]
        if q.get("map") != "posts":
            continue
        yield trials.fresh(q, "briefed") | {"terrain": "surface", "guidance": "use"}


def plan(root):
    parent = road_search.build(
        root, road_rejoin.build(root, ed.program(root, ed.source(root)))
    )
    return build(root, road_clear.build(root, road_team.build(root, parent)))


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = plan(root)
    trials.execute(root, int(sys.argv[2]), code, SCRIPT, "detail", subjects())
