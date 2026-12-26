"""Paired continuations. Change only the rolls made after the medic wakes, never the initial patrol."""

import sys
from pathlib import Path

from . import refuge_relief as relief
from . import rejoin
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "87d9203cfc018980f2366310953b7bcc5f39dc347b3a5fa7aaa7c1b6577e6f0d"


def build(root):
    b = root / "vault" / PARENT
    if not b.exists():
        b = relief.build(root)
    require(b.name == PARENT, "different return")
    f = opened(b)
    change(
        f,
        relief.camp.DAY,
        [
            (
                "    const tag=JSON.stringify(['vault/approach/v2',seed,level,...scope,...key]);",
                """    // The gate and witness are outside this repeat.
    const response=proposal.repeat>0&&clock()>=14508&&clock()<14760?['saved-ward',proposal.retry,proposal.repeat]:[];
    const tag=JSON.stringify(['vault/approach/v2',seed,level,...scope,...key,...response]);""",
            ),
        ],
    )
    change(
        f,
        relief.camp.POLICY,
        [
            (
                "    if(!up(p,id))return 'healer down';",
                """    if(!up(p,id)){
      p.lastChance();
      if(!up(p,id))return 'healer down';
    }""",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    return relief.driver().replace(
        "proposal:{message:q.message", "proposal:{repeat:q.repeat,message:q.message"
    )


def cases(root, inputs):
    for q in relief.cases(root, inputs):
        if q["message"]:
            for n in range(9):
                yield q | {"repeat": n}


if __name__ == "__main__":
    p = Path(sys.argv[1])
    b = build(p)
    print(b.name, digest(driver()), flush=True)
    rejoin.execute(
        p, int(sys.argv[2]), b, driver(), "again", list(cases(p, rejoin.frozen()))
    )
