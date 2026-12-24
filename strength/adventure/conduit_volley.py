"""Follow the last identified, bloodied conduit, before any sign of the link."""

import sys
from pathlib import Path

from . import rejoin, vault_advance
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "a89bac4eb8d9a761ad763bf6207587303e734a6d6fcd475ae5cd09a99fd7cea1"
ARMS = ("cantrip", "combined", "separate")


def build(root):
    parent = root / "vault" / PARENT
    if not parent.exists():
        parent = vault_advance.build(root)
    require(parent.name == PARENT, "wrong patrol")
    f = opened(parent)
    change(
        f,
        "doomvault_approach.mjs",
        [
            (
                "offset:opt.offset,westPriority:opt.priority,",
                "finish:opt.finish!=='cantrip',offset:opt.offset,westPriority:opt.priority,",
            ),
            (
                "          hits.push(hit(target,rolls.reduce((a,b)=>a+b,0),'force',name,{by:id}));",
                """          if(incoming.includes(target)){
            note('focus-volley',{actor:id,target,rank,rolls,finish:opt.finish,
              seen:visibleTargets(id).filter(i=>incoming.includes(i)&&able(i)&&kind(i)==='Dread Warrior'),
              atRange:dist(id,target),bloody:body(target).hp*2<=body(target).maxHp});
          }
          if(incoming.includes(target)&&opt.finish==='separate'){
            // Four darts are committed together. Never move an unused dart.
            rolls.forEach((amount,i)=>hits.push(hit(target,amount,'force',name,{by:id,beam:i+1})));
          }else hits.push(hit(target,rolls.reduce((a,b)=>a+b,0),'force',name,{by:id}));""",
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
                """      // Neither exact HP nor the controller's clock is available here.
      if(id==='wizard'&&v.visible.finish&&group.length===1&&group[0].bloodied){
        const choice=a.find(is('cast-magic-missile',{target:group[0].id,rank:2,route:'slot'}));
        if(choice)return choice;
      }
"""
                + mark,
            )
        ],
    )
    return seal(root / "vault", f)


def driver():
    return (
        vault_advance.driver()
        .replace(
            "proposal:{offset:q.offset", "proposal:{finish:q.finish,offset:q.offset"
        )
        .replace(
            " return {q,approachMoves,",
            """ const volley=r.history.filter(e=>e.kind==='focus-volley');
 return {q,volley,approachMoves,""",
        )
    )


def cases(records):
    for ref in vault_advance.cases(records):
        if not ref["offset"] or ref["retry"]:
            continue
        for retry in range(65):
            for arm in ARMS:
                yield ref | {"retry": retry, "finish": arm}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    package = build(root)
    print(package.name, digest(driver()), flush=True)
    rejoin.execute(
        root,
        int(sys.argv[2]),
        package,
        driver(),
        "conduit",
        list(cases(rejoin.frozen())),
    )
