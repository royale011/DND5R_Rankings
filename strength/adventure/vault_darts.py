"""Spend low ranks against a cluster of visible wounded conduits. Never retarget mid-volley."""

import sys
from pathlib import Path

from . import rejoin
from . import vault_resume as base
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

HERE = Path(__file__).parent
PARENT = "68ba15d889480d09eef2fe450589b062590372ae10f5b67e0df1ca964f0ba3e4"


def build(root):
    p = root / "vault" / PARENT
    if not p.exists():
        p = base.build(root)
    require(p.name == PARENT, "missing paid return")
    f = opened(p)
    f["missiles.json"] = encode(
        [
            read("spells/spells-xphb.json", "/spell/220"),
            read(
                "book/book-xphb.json",
                "/bookData/0/data/1/entries/17/entries/4/entries/1",
            ),
        ]
    )
    anchor = "  function install({adapters,ordinary,mutation,yes}){"
    change(
        f,
        "doomvault_approach.mjs",
        [
            (
                anchor,
                (HERE / "vault_darts.js.inc").read_text()
                + "\n"
                + anchor
                + "\n    installSpread(adapters,mutation,yes);",
            )
        ],
    )
    here = "      const priority=e=>Number(e.id==='troll35')"
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            (
                here,
                """      const darts=a.find(is('cast-dart-spread'));
      if(darts)return darts;
"""
                + here,
            )
        ],
    )
    return seal(root / "vault", f)


def driver():
    return (
        base.driver()
        .replace("proposal:{priority:", "proposal:{split:true,priority:")
        .replace(
            " return {q,learned,",
            """ const darts=r.history.filter(x=>x.kind==='spread');
 return {q,darts,learned,""",
        )
    )


def cases(records):
    for q in base.cases(records):
        if q["priority"] == "focus":
            yield q | {"split": True}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    p = build(root)
    print(p.name, digest(driver()), flush=True)
    rejoin.execute(
        root, int(sys.argv[2]), p, driver(), "darts", list(cases(rejoin.frozen()))
    )
