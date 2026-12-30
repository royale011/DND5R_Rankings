"""Recheck the second turn of the alert group after a blast. Real movement, no free attack."""

import sys
from pathlib import Path

from . import rejoin
from . import vault_confirm as controls
from . import vault_repeat as base
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = controls.PARENT


def build(root):
    p = root / "vault" / PARENT
    if not p.exists():
        p = base.build(root)
    require(p.name == PARENT, "unmatched chamber")
    f = opened(p)
    m = "doomvault_approach.mjs"
    change(
        f,
        m,
        [
            (
                "const dice=lane('cast',id,name,target);",
                "const dice=lane('cast',id,name,name==='Fireball'&&target==='open-west'?threshold:target);",
            ),
            (
                "  const zones=['gap32','far32'];",
                """  const zones=['gap32','far32'];
  let struckAt=null;
  const lines=['close-left','close-center','close-right'];
  for(const [i,k] of lines.entries()){
    loc(k,'32',B,[-5,5*(i-1),0]);
    link('west-of-court',k,25);
  }
  loc('open-west','32',B,[-25,0,0]);
  if(w.proposal.offset)zones.push('open-west');""",
            ),
            (
                "const dist=(a,b)=>same(a,b)?Math.max(a===b?0:5,pointDist(coords(a),coords(b))):Infinity;",
                """const dist=(a,b)=>same(a,b)?Math.max(a===b?0:5,
    lines.includes(at(a))||lines.includes(at(b))?rule.distance(coords(a),coords(b)):pointDist(coords(a),coords(b))):Infinity;""",
            ),
            (
                "    loss(h.id);",
                """    if(incoming.includes(h.id)&&h.amount>0&&h.type==='fire'&&at(h.id)===threshold&&struckAt===null)
      struckAt=clock();
    loss(h.id);""",
            ),
            (
                "    westPriority:opt.priority,",
                "    offset:opt.offset,westPriority:opt.priority,",
            ),
            (
                "    if(incoming.includes(id)){",
                """    if(incoming.includes(id)){
      if(struckAt!==null&&clock()>struckAt&&at(id)===threshold&&kind(id)==='Dread Warrior'&&
          body(id).speed>=25&&intruders.some(g=>able(g)&&visible(id,g)&&at(g)==='area32')){
        const open=lines.find(k=>!incoming.some(i=>at(i)===k&&able(i)));
        if(open)return open;
      }""",
            ),
            (
                "      note('guard-move',{actor:ctx.actorId,...payload,sourceRef:REF});",
                """      note('guard-move',{actor:ctx.actorId,...payload,sourceRef:REF});
      if(lines.includes(payload.to)){
        note('close-ranks',{actor:ctx.actorId,struckAt,from:place(payload.from).xyz,to:place(payload.to).xyz,
          feet:rule.distance(place(payload.from).xyz,place(payload.to).xyz),speed:body(ctx.actorId).speed});
      }""",
            ),
        ],
    )
    mark = "        const point=group[0].at;"
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            (
                mark,
                """        if(v.visible.offset&&v.visible.spaces.some(p=>p.point==='open-west'&&p.count>=2)){
          const aim=a.find(is('cast-fireball',{target:'open-west',rank:5,route:'slot'}));
          if(aim)return aim;
        }
"""
                + mark,
            )
        ],
    )
    return seal(root / "vault", f)


def driver():
    return (
        base.driver()
        .replace("proposal:{retry:q.retry", "proposal:{offset:q.offset,retry:q.retry")
        .replace(
            " return {q,darts,",
            """ const approachMoves=r.history.filter(e=>e.kind==='close-ranks');
 const advanceBudget=audit.filter(e=>e.type==='completion'&&e.actorId?.startsWith('west-')).map(e=>[e.at,e.actorId,e.adapterId,e.channel]);
 return {q,approachMoves,advanceBudget,darts,""",
        )
    )


def cases(records):
    for q in base.cases(records):
        if q["chosen"] not in ("press", "rested"):
            continue
        for offset in (False, True) if q["chosen"] == "press" else (False,):
            yield q | {"offset": offset, "move": True}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    p = build(root)
    print(p.name, digest(driver()), flush=True)
    rejoin.execute(
        root, int(sys.argv[2]), p, driver(), "advance", list(cases(rejoin.frozen()))
    )
