"""Condition on a successful first Medicine check, preserving all later rolls."""

import sys
from pathlib import Path

from . import cloud_flanks as flanks
from . import rejoin
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "565f10a13e0c1b44ca8b70d63bad2efd416027666f91bcb1fcac4c33e168b0df"


def build(root):
    b = root / "vault" / PARENT
    if not b.exists():
        b = flanks.build(root)
    require(b.name == PARENT, "stale split")
    f = opened(b)
    change(
        f,
        "doomvault.mjs",
        [
            (
                "const roll=allyState(target)!=='dying'?null:lane('aid',actor,target).die(20),mod=a.p.mod.Medicine-2*a.exhaust;",
                """const draw=allyState(target)!=='dying'?null:lane('aid',actor,target).die(20),mod=a.p.mod.Medicine-2*a.exhaust;
       const first=clock()===14436&&actor==='warlock'&&target==='cleric'&&proposal.helpNow;
       if(first&&(draw!==3||mod!==1))throw Error('different condition');
       const roll=first?9:draw;""",
            )
        ],
    )
    return seal(root / "vault", f)


def cases(root, inputs):
    for q in flanks.cases(root, inputs):
        if q["helpNow"]:
            yield q | {"firstCare": 9}


def driver():
    return flanks.driver()


if __name__ == "__main__":
    root = Path(sys.argv[1])
    b = build(root)
    jobs = list(cases(root, rejoin.frozen()))
    require(len(jobs) == 24, "expected paired first aid")
    print(b.name, digest(driver()), flush=True)
    rejoin.execute(root, int(sys.argv[2]), b, driver(), "care", jobs)
