"""Where an ally could intervene, reopen before the unpaid cost, preserving both hands."""

import json
import sys
from pathlib import Path

from . import rejoin, rejoin_boost, rejoin_coach
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "a8fdb4777bca3b83fe212d00a7da9593af7449b58a75eede82f7f85b5f6f1edd"


def build(root):
    code = root / "vault" / PARENT
    if not code.exists():
        code = rejoin_boost.build(root)
    require(code.name == PARENT, "changed prep")
    f = opened(code)
    rejoin_coach.bind(f)
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            (
                "  if(living.some(id=>current(p.view(id)).length)){",
                """  if(living.some(id=>p.view(id).visible.hearsMovement)&&!living.some(id=>current(p.view(id)).length))p.waitRound();
  if(living.some(id=>current(p.view(id)).length)){""",
            ),
            (
                "        if(!v.visible.held.includes(key)){",
                """        if(v.visible.held.includes('shortbow')){
          const put=v.attempts.find(is('stow',{item:'shortbow',channel:'free'}));
          if(put)return put;
        }
        if(!v.visible.held.includes(key)){""",
            ),
            (
                "  }else if(!arrived)return 'laboratory companions';",
                """  }else if(!arrived){
    // Payment on Kelson has already occurred. Face the same problem as in
    // a delayed healing, even if it is the rogue who is missing this time.
    const id='wizard';
    if(!p.view(id).own.state.hp||!p.view(id).visible.laboratoryCeasefire||
       p.view(id).visible.enemies.some(e=>!e.down))return 'unsafe to search';
    options.check('missing');
    if(!walkTo(p,id,'area32'))return 'court inaccessible';
    const hold=tend(p,id,options);
    if(hold==='requested'){
      if(!told||!walkTo(p,id,'area32')||!walkTo(p,id,'area31'))return hold;
    }else if(hold)return hold;
    else if(!march(p,['area32','area31']))return 'not regrouped';
  }""",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    base = rejoin_boost.driver()
    advice = rejoin_coach.driver()
    i = advice.index(" if(!phase.stop&&!phase.support&&id===W")
    j = advice.index(" if(!phase.aided&&!phase.stop", i)
    start = " let worst=0;"
    require(base.count(start) == 1, "new caster")
    base = base.replace(start, " if(permitAdvice){" + advice[i:j] + " }\n" + start)
    base = base.replace("let rescue;", "let rescue,permitAdvice;").replace(
        "rescue=q.recovery;", "rescue=q.recovery;permitAdvice=q.coach;"
    )
    base = base.replace(
        " const gap=phases.find",
        """ const casualty=phases.find(z=>z.down&&!z.up);
 if(casualty){
   const target=casualty.id;
   for(let n=0;n<3;n++){
     let tried=false,stop=false;
     for(const id of [A,'rogue']){
       if(id===target)continue;
       const see=v=>v.visible.people.some(z=>z.id===target&&!z.conscious&&z.prone);
       const a=p.view(id);
       if(!a.own.state.hp||!see(a)||a.visible.enemies.some(e=>!e.down||e.unstable))continue;
       const earlier=a.visible.assessed.find(z=>z[0]===target);
       if(earlier&&earlier[1]!=='dying')continue;
       const ok=select(p,id,'bind-wounds',{target});
       if(ok){
         tried=true;
         const after=p.view(id).visible.assessed.find(z=>z[0]===target);
         if(after&&after[1]!=='dying'){stop=true;break;}
       }
     }
     if(stop||!tried)break;
   }
 }
 const gap=phases.find""",
    )
    return base.replace(
        " return {q,invested,",
        """ const coaching=r.history.filter(e=>['coach-gate','coach-used'].includes(e.kind));
 return {q,coaching,invested,""",
    )


def scope(v):
    # A missing companion, an attempted key recovery or a confirmed death
    # before the gate, regardless of eventual die rolls or delivery.
    if v["stop"] == "laboratory companions" or any(
        x["stage"] == "contact" for x in v["branch"]
    ):
        return "court"
    if (
        any(e["kind"] == "attended" and e["status"] == "dead" for e in v["treatment"])
        and v["start"]["cause"] is None
    ):
        return "gate"
    if due(v):
        return "arrival"
    return None


def due(v):
    if not v["boundary"] or not v["boundary"][0]["called"]:
        return False
    crossed = [e[0] for e in v["receipts"] if e[2] == "cross-black" and e[5] == "g31"]
    return bool(crossed) and max(crossed) < v["boundary"][0]["at"] + 6


def cases(source):
    for v in source.values():
        kind = scope(v)
        if kind:
            for advice in (False, True) if kind == "gate" else (False,):
                yield v["q"] | {"coach": advice, "extra": kind}


def key(q):
    return tuple(q[k] for k in ("level", "seed", "lane", "boost", "omit"))


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    old = {}
    for q in rejoin_boost.cases(rejoin.frozen()):
        path = root / "boost" / (digest(q) + ".json")
        v = json.loads(path.read_bytes())
        require(
            v["q"] == q
            and v["code"] == PARENT
            and v["driver"] == digest(rejoin_boost.driver()),
            "not early",
        )
        old[key(q)] = v
    rejoin.execute(root, int(sys.argv[2]), code, driver(), "field", list(cases(old)))
