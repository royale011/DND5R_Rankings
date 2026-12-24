"""Explain the job to a qualified observer. They never receive the key or take its backlash."""

import sys
from pathlib import Path

from . import rejoin, rejoin_pause
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "4e3840edf61f34eadc69cc7e10909f77a93586a41683f83ffd4c5a6ac855478f"


def build(root):
    code = root / "vault" / PARENT
    if not code.exists():
        code = rejoin_pause.build(root)
    require(code.name == PARENT, "changed mage")
    f = opened(code)
    bind(f)
    return seal(root / "vault", f)


def bind(f):
    mark = "  ordinary('disrupt',"
    change(
        f,
        "doomvault.mjs",
        [
            (
                mark,
                """  let coach=null;
  function alongside(id,target,gate){
    return id==='warlock'&&target==='wizard'&&canAct(id)&&canAct(target)&&
     at(id)===at(target)&&at(id)===gate+'-rim'&&gates.canDisrupt(target,gate)&&
     body(id).p.trained.has('Arcana')&&full.visible(id,target)&&
     knows(id,'need-disruption')&&knows(id,'black-gate-nature')&&
     !full.view(id).enemies.some(e=>!e.down||e.unstable);
  }
  ordinary('coach',ref('Help'),o=>o.actorId==='warlock'&&channel(o.actorId,'main')?
    ['g31','g33'].filter(g=>alongside(o.actorId,'wizard',g)&&!gates.disrupted().includes(g))
      .map(gate=>({gate,target:'wizard'})):[],()=>yes(),ctx=>{
    coach={helper:ctx.actorId,operator:ctx.attempt.target,turn:current(ctx.actorId).id,
           gate:ctx.attempt.gate,since:clock(),trained:true};
    notes('coach-gate',coach);
  });
  function advantage(actor,gate){
    const token=coach;
    coach=null;
    const valid=token&&actor===token.operator&&gate===token.gate&&clock()<token.since+6&&
     current(token.helper)?.id===token.turn&&alongside(token.helper,actor,gate);
    if(valid)notes('coach-used',token);
    return !!valid||gates.advantage(gate);
  }
"""
                + mark,
            ),
            (
                "dc:15},gates.advantage(ctx.attempt.gate));",
                "dc:15},advantage(ctx.actorId,ctx.attempt.gate));",
            ),
        ],
    )


def driver():
    s = rejoin_pause.driver()
    anchor = " if(!phase.stop&&!phase.support&&castSelf"
    require(s.count(anchor) == 1, "different spell")
    s = s.replace(
        anchor,
        """ if(!phase.stop&&!phase.support&&id===W&&p.view(A).own.state.hp>0&&
    p.view(A).visible.at===name+'-rim'&&!current().visible.enemies.some(e=>!e.down||e.unstable)){
   const ally=p.view(A);
   if(!knows(ally,'need-disruption')||!knows(ally,'black-gate-nature'))explain(p);
   if(knows(p.view(A),'need-disruption')&&knows(p.view(A),'black-gate-nature')){
     p.waitRound();
     phase.aided=!!select(p,A,'coach',{target:W,gate:name});
   }
 }
 if(!phase.aided&&!phase.stop&&!phase.support&&castSelf""",
    )
    return s.replace(
        " return {q,rests:",
        """ const coaching=r.history.filter(e=>['coach-gate','coach-used'].includes(e.kind));
 return {q,coaching,rests:""",
    )


def cases(records):
    # Same six branches on both grids, including the times when a healer
    # is still there or the alert prevents any attempt.
    for v in records.values():
        if v["stop"] == "Kelson":
            for backup in (False, True):
                yield v["q"] | {
                    "white": "recover",
                    "passKey": True,
                    "quietClock": False,
                    "breathe": False,
                    "castSelf": backup,
                    "coach": True,
                }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    qs = sorted(cases(rejoin.frozen()), key=lambda x: -x["seed"])
    rejoin.execute(root, int(sys.argv[2]), code, driver(), "coach", qs)
