"""Syranna's printed warning, several visible warriors and the remaining Fireball slot."""

import sys
from pathlib import Path

from . import rejoin, roving
from . import vault_rise as prior
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

PARENT = "04e5b9410024cd76f0d1eca672fa2f63996f1fb1ce4533a9930558272d49d43d"


def build(root):
    p = root / "vault" / PARENT
    if not p.exists():
        p = prior.build(root)
    require(p.name == PARENT, "alert moved")
    f = opened(p)
    f["briefing.json"] = encode(read(roving.BOOK, roving.ZONE + "/6/entries/9/items/7"))
    anchor = "          entryGrants.add(id);"
    change(
        f,
        "doomvault.mjs",
        [
            (
                anchor,
                """          if(pcIds.includes(id)){
            observe(ctx,id,[{sense:'hearing',subject:'dread-warrior',predicate:'relay-danger',value:true}],ref('introduction'));
            notes('relay-briefing',{actor:id});
          }
"""
                + anchor,
            )
        ],
    )
    a = "doomvault_approach.mjs"
    change(
        f,
        a,
        [
            (
                "    burnNotice:w.proposal",
                """    westPriority:opt.priority,
    relayThreat:w.known(id).some(z=>z.subject==='dread-warrior'&&z.predicate==='relay-danger')&&opt.identify?
      visibleTargets(id).filter(j=>incoming.includes(j)&&kind(j)==='Dread Warrior'&&able(j)):[],
    burnNotice:w.proposal""",
            ),
        ],
    )
    # The high-slot supplement is never substituted for an already selected
    # fourth-level area spell. Both policies pay for the identical first cast.
    mark = "      const focus=seen.slice().sort((a,b)=>Number(b.id==='troll35')-Number(a.id==='troll35'));"
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            (
                mark,
                """      const marked=e=>v.visible.relayThreat.includes(e.id);
      const group=seen.filter(marked);
      // Choose the cluster only if at least two known, active conduits
      // share it. No exact enemy HP, damage rolls or Var clock.
      if(id==='wizard'&&v.visible.westPriority==='press'&&group.length>=2){
        const point=group[0].at;
        const high=a.find(d=>is('cast-fireball',{target:point,rank:5,route:'slot'})(d));
        if(group.every(g=>g.at===point)&&high&&!v.visible.unsafe.includes(point))return high;
      }
      const priority=e=>Number(e.id==='troll35')+2*Number(marked(e));
      const focus=seen.slice().sort((a,b)=>priority(b)-priority(a));""",
            )
        ],
    )
    return seal(root / "vault", f)


def driver():
    return (
        prior.driver()
        .replace(
            "proposal:{picket:",
            "proposal:{priority:q.priority,identify:q.identify,picket:",
        )
        .replace(
            " return {q,west,",
            """ const learned=r.history.filter(e=>e.kind==='relay-briefing');
 return {q,learned,west,""",
        )
    )


def cases(records):
    for q in prior.cases(records):
        if q["arm"] != "banish-local" or q["shield"] not in (
            "hidden",
            "open",
            "second",
        ):
            continue
        for priority in ("focus", "press") if q["watchRest"] else ("focus",):
            yield q | {"priority": priority, "identify": True}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    p = build(root)
    print(p.name, digest(driver()), flush=True)
    rejoin.execute(
        root, int(sys.argv[2]), p, driver(), "warned", list(cases(rejoin.frozen()))
    )
