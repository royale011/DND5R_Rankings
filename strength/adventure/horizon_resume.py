"""Resume a disclosed recovery, never magically returning an item to its former owner."""

import json
import sys
from pathlib import Path

from . import horizon_exile as parent
from . import horizon_ward as ward
from . import rejoin
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest


def build(root):
    p = root / "vault" / parent.PARENT
    if not p.exists():
        p = ward.build(root)
    require(p.name == parent.PARENT, "wrong recovery")
    f = opened(p)
    name = "doomvault_approach_policy.mjs"
    insert = """  if(options.returned){
    if(!party.every(i=>p.view(i).own.state.hp&&where(p,i)==='area32'&&
          !p.view(i).visible.enemies.some(g=>!g.down||g.unstable)))return 'not assembled';
    const id='wizard';
    for(const sender of others){
      if(sender!==id&&p.view(sender).visible.held.includes(key))
        select(p,sender,'give',{item:key,target:id});
    }
    if(!p.view(id).visible.held.includes(key))return 'no key';
    if(!walkTo(p,id,'stone32')||!select(p,id,'contact-stone')||
      !knowsZones(p.view(id),key,'Dread Legion Outpost','Hall of Necromancy')||
      !walkTo(p,id,'area32'))return 'no instruction';
  }else{
    const stopped=reachCourt(p,options);if(stopped)return stopped;
  }"""
    change(
        f,
        name,
        [("  const stopped=reachCourt(p,options);if(stopped)return stopped;", insert)],
    )
    return seal(root / "vault", f)


def driver():
    text = ward.driver()
    original = next(x for x in text.splitlines() if "let stop=reachLaboratory" in x)
    more = original[original.index("reachLaboratory") :].replace(
        "p,{check", "p,{returned:true,check"
    )
    begin = " const start={at:p.result().at,actors:actors(),log:hash(day.session.audit()),cause:stop};"
    require(text.count(begin) == 1, "different handoff")
    return text.replace(
        begin, " if(stop==='reassess'){check('recovered');stop=" + more + "}\n" + begin
    )


def cases(baselines):
    affected = {
        (k[0], k[1], k[3]) for k, v in baselines.items() if v["stop"] == "reassess"
    }
    for k, v in baselines.items():
        if (k[0], k[1], k[3]) in affected:
            yield v["q"] | {"recovered": True}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    old = {}
    for q in ward.cases(rejoin.frozen(), ("keep", "aid4", "ward-key", "ward-medic")):
        k = q["level"], q["seed"], q["lane"], q["arm"]
        v = json.loads((root / "wards" / (digest(q) + ".json")).read_bytes())
        require(
            v["q"] == q
            and v["code"] == parent.PARENT
            and v["driver"] == digest(ward.driver()),
            "lost state",
        )
        old[k] = v
    rejoin.execute(root, int(sys.argv[2]), code, driver(), "regroup", list(cases(old)))
