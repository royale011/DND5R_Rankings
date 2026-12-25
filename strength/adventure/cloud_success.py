"""The successful Arcana branch pays the same action. Not a new independent opening."""

import sys
from pathlib import Path

from . import cloud_passage as passage
from . import rejoin
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "4ac32712cab6db0f95e72dcfbdbee793903d00bf3292d1e5ff1d79731ff7642c"


def build(root):
    p = root / "vault" / PARENT
    if not p.exists():
        p = passage.build(root)
    require(p.name == PARENT, "passage changed")
    f = opened(p)
    change(
        f,
        "doomvault.mjs",
        [
            (
                "const d=i=>details.operation==='disrupt'?shot(details.gate,'arcana',i,20):dice.die(20);",
                """const d=i=>{
      if(details.operation!=='disrupt')return dice.die(20);
      const raw=shot(details.gate,'arcana',i,20);
      if(details.gate!=='g33'||attempts.get(details.gate)!==1)return raw;
      if(ctx.actorId!=='rogue'||advantage||mod!==2||i||raw!==7)throw Error('different operator');
      return 13;
    };""",
            )
        ],
    )
    return seal(root / "vault", f)


def driver():
    return passage.driver()


def cases(root, inputs):
    for q in passage.cases(root, inputs):
        if q["remind"]:
            yield q | {"firstArcana": 13}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    b = build(root)
    rows = list(cases(root, rejoin.frozen()))
    require(len(rows) == 24, "different operators")
    print(b.name, digest(driver()), flush=True)
    rejoin.execute(root, int(sys.argv[2]), b, driver(), "success", rows)
