"""Known threat without an extra clue. Try an available lower slot before the warning."""

import sys
from pathlib import Path

from . import rejoin
from . import sentinel_channel as clash
from . import sentinel_prevent as base
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

LIVE = "25fa8770b78da4b063f8633d96a0e528d12d8b7f5791613aaf7213f5833632af"


def build(root, continue_fight=False):
    p = clash.build(root) if continue_fight else base.build(root)
    require(p.name == (LIVE if continue_fight else clash.PARENT), "different sentry")
    f = opened(p)
    change(
        f,
        "doomvault_approach.mjs",
        [
            (
                "    prevent:aware(id),",
                "    prevent:aware(id),lastAttempt:firstSeen!==null&&clock()===firstSeen+12,",
            ),
            (
                "          hits.push(hit(target,rolls.reduce((a,b)=>a+b,0),'force',name,{by:id}));",
                """          if(incoming.includes(target)){
            const seen=visibleTargets(id).filter(i=>incoming.includes(i)&&able(i)&&kind(i)==='Dread Warrior');
            note('focus-volley',{actor:id,target,rank,rolls,finish:opt.finish,seen,
             atRange:dist(id,target),bloody:body(target).hp*2<=body(target).maxHp});
          }
          if(incoming.includes(target)&&opt.finish==='separate')
            rolls.forEach((n,i)=>hits.push(hit(target,n,'force',name,{by:id,beam:i+1})));
          else hits.push(hit(target,rolls.reduce((a,b)=>a+b,0),'force',name,{by:id}));""",
            ),
        ],
    )
    mark = "      const darts=a.find(is('cast-dart-spread'));"
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            (
                mark,
                """      if(id==='wizard'&&v.visible.lastAttempt&&group.length===1&&group[0].bloodied){
        const choice=a.find(is('cast-magic-missile',{target:group[0].id,rank:2,route:'slot'}));
        if(choice)return choice;
      }
"""
                + mark,
            )
        ],
    )
    return seal(root / "vault", f)


def driver(continue_fight=False):
    text = clash.driver() if continue_fight else base.driver()
    return text.replace("proposal:{", "proposal:{finish:q.finish,").replace(
        " return {q,",
        """ const volley=r.history.filter(e=>e.kind==='focus-volley');
 return {q,volley,""",
    )


def cases(records):
    for q in base.cases(records):
        if not q["lesson"]:
            for finish in ("combined", "separate"):
                yield q | {"finish": finish}


def follow(record):
    q = record["q"]
    require(record["stop"] == "var" and record["at"] == 14436, "not connected")
    return clash.trials(q)


def run(work, n):
    code = build(work)
    print(code.name, digest(driver()), flush=True)
    jobs = list(cases(rejoin.frozen()))
    rejoin.execute(work, n, code, driver(), "missile", jobs)
    import json

    pending = []
    for q in jobs:
        v = json.loads((work / "missile" / (digest(q) + ".json")).read_bytes())
        if v["stop"] == "var":
            pending.append(follow(v))
    code = build(work, True)
    print(code.name, digest(driver(True)), flush=True)
    rejoin.execute(work, n, code, driver(True), "missile_link", pending)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
