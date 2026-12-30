"""A failed spell leaves later choices. Check the movement turn before spending its action."""

import sys
from pathlib import Path

from . import rejoin
from . import vault_notice as prior
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "a80278534bba50bc543399a87fa35752010cb77205455bf8481f3fd6537cd2df"


def build(root):
    p = root / "vault" / PARENT
    if not p.exists():
        p = prior.build(root)
    require(p.name == PARENT, "new warning")
    f = opened(p)
    apply(f)
    return seal(root / "vault", f)


def apply(f):
    m = "doomvault_approach_policy.mjs"
    anchor = "    p.turn(id,v=>help(id,v)??v.attempts.find(is('walk',{to:'white35-rim'}))??null);"
    change(
        f,
        m,
        [
            (
                anchor,
                """    p.turn(id,v=>{
      const aid=help(id,v);if(aid)return aid;
      if(id==='cleric'&&v.visible.knowsBarrier&&v.visible.enemies.some(e=>!e.down)){
        const d=v.attempts.find(x=>x.adapterId==='cast-aid'&&x.rank===4&&!x.targets.includes('rogue'));
        if(d)return d;
      }
      return v.attempts.find(is('walk',{to:'white35-rim'}))??null;
    });""",
            )
        ],
    )


def driver():
    return prior.driver()


def cases(records):
    for q in prior.cases(records):
        if q["notice"] == "discovered":
            yield q | {"moveAid": True}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    p = build(root)
    print(p.name, digest(driver()), flush=True)
    rejoin.execute(
        root, int(sys.argv[2]), p, driver(), "moving", list(cases(rejoin.frozen()))
    )
