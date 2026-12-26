"""Allied movement does not pre-spend the action. Inspect a live Var link before casting."""

import sys
from pathlib import Path

from . import rejoin
from . import vault_darts as support
from . import vault_resume as base
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "151837aef1009d9f8e4a10aad4b96daf4d96b0ef0f285ca8c07d09e6f82f0fd8"


def build(root):
    p = root / "vault" / PARENT
    if not p.exists():
        p = support.build(root)
    require(p.name == PARENT, "different relief")
    f = opened(p)
    mark = "      if(v.visible.at==='area31')return v.attempts.find(is('walk',{to:'area32'}))??null;"
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            (
                mark,
                mark
                + """
      if(v.visible.at==='area32'&&v.visible.enemies.some(g=>!g.down||g.unstable))
        return respond(id,v,x=>x.visible.enemies.filter(g=>!g.down||g.unstable));""",
            )
        ],
    )
    mark = "    note('west-link',{live,first:firstSeen,book:w.book()});"
    change(
        f,
        "doomvault_approach.mjs",
        [
            (
                mark,
                mark
                + """
    // Evidence only. Nothing is cast on the sight of glowing eyes.
    const threats=pcIds.filter(able).map(id=>{
      const m=member(id),a=body(id);
      const seen=live.filter(g=>visible(id,g)&&meter(id,at(g))<=60).map(g=>
        ({id:g,distance:meter(id,at(g)),from:coords(id),to:coords(g)}));
      const access=m.access();
      const ready=a.prepared.has('Counterspell');
      const path=ready&&a.react&&held.get(id).size<2&&session().canReactNow(id)?
       a.can('Counterspell',3,{offTurn:true,adventureFamily:'slot',material:true}):null;
      return {id,seen,ready,path,slots:a.slots.slice(),free:held.get(id).size<2,dc:a.p.dc??null,
        prepared:[...a.prepared].filter(z=>['Dispel Magic','Counterspell'].includes(z)),
        grants:access.grants.filter(g=>g.resource==='Counterspell'&&g.acquisition!=='eligible').map(g=>g.route),
        reaction:a.react,actorAt:at(id)};
    });
    note('west-options',{threats});""",
            )
        ],
    )
    return seal(root / "vault", f)


def driver():
    return support.driver().replace("proposal:{split:true,", "proposal:{split:q.split,")


def cases(records):
    for q in base.cases(records):
        for split in (False, True) if q["priority"] == "focus" else (False,):
            yield q | {"split": split, "assistOnArrival": True}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    p = build(root)
    print(p.name, digest(driver()), flush=True)
    rejoin.execute(
        root, int(sys.argv[2]), p, driver(), "respond", list(cases(rejoin.frozen()))
    )
