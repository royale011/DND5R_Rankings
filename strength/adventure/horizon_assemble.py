"""Do not charge a whole additional turn when a second interaction can use the action."""

import sys
from pathlib import Path

from . import horizon_courier as parent
from . import horizon_shelter, rejoin
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "d84e8de88d0fe9352728fcacac88f54297e8fcbc175c0bf6105bdd3ddb902612"


def build(root):
    p = root / "vault" / PARENT
    if not p.exists():
        p = parent.build(root)
    require(p.name == PARENT, "changed supply")
    f = opened(p)
    dest = "doomvault_approach_policy.mjs"
    change(
        f,
        dest,
        [
            (
                "  if(select(p,id,'take',{item:'key-troll'}))select(p,id,'stow',{item:'key-troll'});",
                """  p.turn(id,v=>{
    if(v.visible.held.includes('key-troll'))return v.attempts.find(is('stow',{item:'key-troll',channel:'main'}))??null;
    return v.attempts.find(is('take',{item:'key-troll',channel:'free'}))??null;
  });""",
            ),
            (
                "  if(walker&&party.every(",
                "  if(options.investigate&&walker&&party.every(",
            ),
            (
                "    if(!march(p,[...path].reverse(),[walker]))return 'no return from door';",
                """    if(!march(p,[...path].reverse(),[walker]))return 'no return from door';
    if(party.some(id=>alert(p.view(id))))return 'renewed threat';
    p.waitRound();""",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    return parent.driver().replace(
        "p,{check,ward:q.ward", "p,{check,investigate:q.investigate,ward:q.ward"
    )


def cases(records):
    for q in horizon_shelter.cases(records):
        for investigate in (False, True):
            yield q | {"investigate": investigate}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    rejoin.execute(
        root, int(sys.argv[2]), code, driver(), "assemble", list(cases(rejoin.frozen()))
    )
