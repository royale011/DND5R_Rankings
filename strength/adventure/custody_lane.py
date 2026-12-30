"""Apply the same occupancy rule to every H2 treatment on both grids."""

import sys
from collections import defaultdict
from pathlib import Path

from strength.storage import ROOT

from . import custody_bank as bank
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

f, c = bank.f, bank.c
PLANS = ("old", "carry", "look", "both")


def patch(files):
    f.change(
        files,
        "adventure/picket_board.mjs",
        [
            (
                "goal,costly=true,phase=0,allowed",
                "goal,costly=true,phase=0,fallen=[],allowed",
            ),
            (
                "const occupiedSet=",
                "const bodies=new Set(fallen.map(pos));\n  const occupiedSet=",
            ),
            (
                "+5*Number(costly&&brush(n));",
                "+5*Number(costly&&brush(n)||bodies.has(pos(n)));",
            ),
            ("{point:n,step}", "{point:n,step,...(bodies.has(pos(n))?{body:true}:{})}"),
        ],
    )
    f.change(
        files,
        "adventure/ambush_turns.mjs",
        [
            (
                "    const limit=36;",
                """    const limit=36;
    const downSquares=()=>squad().filter(k=>!able(hero(k))).map(spot);
    const corners=note.corners=[];
    const traceLane=(id,start,plan)=>{
      if(!plan.path.some(t=>t.body))return;
      (note.crossings??=[]).push({id,at:frame.now,start,body:downSquares(),path:plan.path});
    };""",
            ),
            (
                "        occupied:busy,blocked,allowed:ok,goal,phase",
                "        occupied:busy,blocked,allowed:ok,goal,phase,fallen:downSquares()",
            ),
            (
                "        r.xy=[...here,0];\n        log('wolf-move'",
                "        traceLane(id,start,{path});r.xy=[...here,0];\n        log('wolf-move'",
            ),
            (
                "        allowed,goal,costly:style",
                "        fallen:player?[]:downSquares(),allowed,goal,costly:style",
            ),
            (
                "      if(r)r.xy=[...plan.end,0];",
                "      if(r){traceLane(id,plan.start,plan);r.xy=[...plan.end,0];}",
            ),
            (
                "        occupied:[...up().filter(k=>k!==id).map(spot),...living().map(pos)],",
                "        occupied:[...squad().filter(k=>k!==id).map(spot),...living().map(pos)],",
            ),
            (
                "        const move=route(at,budget,p=>board.mouth(p)&&p[0]===10||board.rally(p),false,r.id);",
                """        let move=route(at,budget,p=>board.mouth(p)&&p[0]===10||board.rally(p),false,r.id);
        // The scout already has an order to investigate. If his original
        // stop is unavailable, inspect the bend from another legal square.
        // The goal tests terrain only. Reacquire enemies AFTER moving.
        if(move.need===null&&['look','both'].includes(deal.lanePlan)){
          const goal=p=>board.mouth(p)||board.stairs(p);
          const alternative=route(at,budget,goal,false,r.id);
          if(alternative.need!==null){
            const evidence={id:r.id,at:frame.now,rd,start:at,point:alternative.end,
              speed:budget,need:alternative.need,paid:alternative.paid,prefix:note.log.length};
            if(!corners.some(e=>e.id===r.id)||alternative.paid)corners.push(evidence);
            move=alternative;
          }
        }""",
            ),
            (
                "      if(action==='care'&&bankCare",
                "      if(action==='care'&&['carry','both'].includes(deal.lanePlan)&&bankCare",
            ),
            # A reserve has a separate deployment path. Do not pass an active
            # enemy or continue through a body on a free five-foot step.
            (
                "        const to=t.path[t.next],x=roads.cost(deal.grid,t.path[t.next-1],to,m.phase);",
                """        const charge=(a,b,phase)=>{
          const rate=roads.cost(deal.grid,a,b,phase);
          if(!pack.arrival)return rate;
          if(up().some(k=>dist(spot(k),b)===0))return {...rate,feet:Infinity};
          if(rate.kind==='walk'&&downSquares().some(p=>dist(p,b)===0))
            return {...rate,feet:rate.feet+5,body:true};
          return rate;
        };
        const to=t.path[t.next],x=charge(t.path[t.next-1],to,m.phase);""",
            ),
            (
                "const more=roads.cost(deal.grid,t.path[j-1],t.path[j],phase);",
                "const more=charge(t.path[j-1],t.path[j],phase);",
            ),
        ],
    )


def bind(root, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external only")
    dest = out / "programs"
    dest.mkdir(parents=True, exist_ok=True)
    codes = {}
    for k, code in load(root / "ledge", "links").items():
        path = root / "ledge" / "programs" / code
        verify_bundle(path, code)
        files = opened(path)
        patch(files)
        codes[k] = seal(dest, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "changed passage")
    return codes


def combine(home, old):
    rows = defaultdict(list)
    for tag, g, k, records in bank.runs(home, old):
        for x in records:
            rows[k].append((tag, g, x))
    return rows


def run(home, old, root, n, limit):
    require(1 <= n <= 16 and limit >= 0, "physical")
    out = root / ("line" if not limit else "sample")
    codes = bind(root, out)
    for k, rows in combine(home, old).items():
        if limit:
            rows = sorted(rows, key=lambda r: bool(c.v.op(r[2])["stop"]))[:limit]
        qs = [
            dict(x["q"], custody="quiet", lanePlan=plan)
            for tag, g, x in rows
            for plan in PLANS
        ]
        after = c.launch(out, k, codes[k], qs, n)
        for j, plan in enumerate(PLANS):
            ops = [c.v.op(y) for y in after[j :: len(PLANS)]]
            print(
                k,
                plan,
                len(ops),
                *(
                    sum(bool(a.get(m)) for a in ops)
                    for m in ("stop", "corners", "extract", "crossings")
                ),
                flush=True,
            )


if __name__ == "__main__":
    run(*(Path(k) for k in sys.argv[1:4]), int(sys.argv[4]), int(sys.argv[5]))
