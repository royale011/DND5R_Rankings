"""Pre-contact control on the old courtyard lanes; no use of the future rescue sample."""

import sys
from pathlib import Path

from . import grid_policy, handoff_door, roving
from . import legion_court as parent
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "2b70ca920c03574537f1dfb3fd2038fe817788dfe69d3d880eeb0b407c55abac"
MODES = ("previous", *(f"locked-{m}" for m in grid_policy.MODES), *grid_policy.MODES)


def build(root):
    orig = root / "vault" / PARENT
    if not orig.exists():
        orig = parent.build(root)
    require(orig.name == PARENT, "wrong courtyard")
    f = opened(orig)
    f["grid_geometry.mjs"] = (
        Path(roving.__file__).with_name("grid_geometry.mjs").read_bytes()
    )
    change(
        f,
        "doomvault_approach.mjs",
        [
            (
                "import {ring,lengths}",
                "import {grid} from './grid_geometry.mjs';\nimport {ring,lengths}",
            ),
            (
                "  const keys=[];",
                """  // The two new points are on existing project firing lanes.
  // No route, movement destination or knowledge of a closed cell is added.
  const zones=['gap32','far32'];
  loc('gap32','32',B,[25,0,0]);
  loc('far32','32',B,[50,10,0]);
  const rule=grid(w.proposal.lane.endsWith('alternating')?'alternating':'square');
  const meter=(id,point)=>w.proposal.lane==='previous'?pointDist(coords(id),place(point).xyz):rule.distance(coords(id),place(point).xyz);
  function options32(id){
    if(!['square','alternating'].includes(w.proposal.lane)||id!=='wizard'||area(id)!=='32'||!able(id))return [];
    const people=visibleTargets(id).filter(g=>able(g));
    const result=[];
    for(const point of zones){
      if(meter(id,point)>150||intruders.some(g=>area(g)==='32'&&(!visible(id,g)&&id!==g||meter(g,point)<=20)))continue;
      const visibleFoes=people.filter(g=>meter(g,point)<=20);
      if(visibleFoes.length>=2)result.push({point,count:visibleFoes.length});
    }
    return result.sort((a,b)=>b.count-a.count);
  }
  const keys=[];""",
            ),
            (
                "&&pointDist(coords(g),place(point).xyz)<=20",
                "&&(area(id)==='32'?meter(g,point):pointDist(coords(g),place(point).xyz))<=20",
            ),
            (
                "    returning:!!group.tactic",
                "    spaces:options32(id),\n    returning:!!group.tactic",
            ),
            (
                "...ids.map(at),...(openLane(id)",
                "...ids.map(at),...options32(id).map(x=>x.point),...(openLane(id)",
            ),
            (
                "visible(id,g)&&pointDist(coords(g),point.xyz)<=20",
                "visible(id,g)&&(point.area==='32'?meter(g,target):pointDist(coords(g),point.xyz))<=20",
            ),
            (
                "        if(ctx.attempt.target==='line33'){",
                """        if(name==='Fireball'&&place(ctx.attempt.target).area==='32'){
          const aim=ctx.attempt.target;
          const measure=g=>[g,at(g),coords(g),meter(g,aim)];
          note('open-space',{actor:ctx.actorId,aim,center:place(aim).xyz,rank:ctx.attempt.rank,
            targets:payload.hits.map(h=>[...measure(h.id),h.amount]),choices:options32(ctx.actorId),
            seen:visibleTargets(ctx.actorId).filter(able).map(measure),
            team:intruders.filter(g=>area(g)==='32').map(measure)});
        }
        if(ctx.attempt.target==='line33'){""",
            ),
        ],
    )
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            (
                "      if(fire)return fire;",
                """      if(fire)return fire;
      for(const {point} of v.visible.spaces){
        const d=a.filter(x=>is('cast-fireball',{target:point,route:'slot'})(x)&&x.rank<5)
          .sort((x,y)=>x.rank-y.rank)[0];
        if(d)return d;
      }""",
            )
        ],
    )
    return seal(root / "vault", f)


def driver():
    s = parent.driver().replace("proposal:{aim:", "proposal:{lane:q.lane,aim:")
    a = s.index(" const phases=[];")
    b = s.index(" const r=day.result(),audit=", a)
    s = s[:a] + " const phases=[];\n" + s[b:]
    cut = s.index(" return {q,court,")
    return (
        s[:cut]
        + """ const aims=r.history.filter(e=>e.kind==='open-space');
 return {q,at:r.at,rankEligible:false,stop,final,actors:actors(),start,spells,care,shots,salvos,aims,
   doors:responses,lab:terms,loss:scuffle,alert:r.alerts,closures:residents,
   approachTurns:approach.map(e=>[e.at,e.actorId]),progress:r.history.filter(e=>e.kind==='reading-complete').map(e=>e.at)};
}
"""
        + s[s.index("for(const q of JSON.parse(raw))") :]
    )


def cases(rows):
    for (mode, l, s), v in sorted(rows.items()):
        if mode != "post":
            continue
        for lane in MODES:
            yield v["q"] | {
                "lag": 3600,
                "dispatch": "post",
                "detail": {
                    "kind": "unbound",
                    "people": [],
                    "formation": "standard",
                    "rule": "vacant",
                    "tactic": "ending",
                    "stock": {},
                },
                "recovery": "retry",
                "aim": True,
                "lane": lane,
            }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    queue = list(cases(roving.sources()))
    if len(sys.argv) > 3:
        queue = queue[:9]
    handoff_door.execute(root, int(sys.argv[2]), code, driver(), "scope", queue)
