"""Stress the missing first-spell branch for every not-Bloodied wight, not extra openings."""

import sys
from pathlib import Path

from . import friendly_grid as grid
from . import friendly_trial as trial
from . import rejoin, sentinel_report
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

PARENT = "ab4031f127a88ba7e0b5c23ec3ac22f08c9e183975f1efa51aec5900a0a3f853"


def build(root):
    p = root / "vault" / PARENT
    if not p.exists():
        p = grid.build(root)
    require(p.name == PARENT, "different area resolution")
    f = opened(p)
    f["condition.json"] = encode(
        read("book/book-xdmg.json", "/bookData/0/data/1/entries/9/entries/7/entries/4")
    )
    change(
        f,
        "doomvault_approach.mjs",
        [
            (
                "const face=replace?8:lane('west-counter',host,responding.ordinal).die(20);",
                """// Partition the same d20 into 1..13 and 14..20. The face has
        // no further effects. The caster has already paid for Counterspell.
        const face=replace?8:token==='proxy-1'?14:lane('west-counter',host,responding.ordinal).die(20);""",
            )
        ],
    )
    return seal(root / "vault", f)


def driver():
    return grid.driver()


def health(v):
    prior = [h for h in v["hitsWest"] if h["at"] < 14436 and h["id"] == "west-0"]
    return prior[-1]["after"]["hp"] if prior else 45


def cases(inputs):
    _, old = sentinel_report.source(inputs)
    for q in trial.cases(inputs):
        if q["rule"] == "edge" or q["feature"] != "plain":
            continue
        p = old[q["lane"], q["retry"]]
        if 2 * health(p) > 45:
            yield q | {"firstSave": 14}


if __name__ == "__main__":
    work = Path(sys.argv[1])
    code = build(work)
    print(code.name, digest(driver()), flush=True)
    rejoin.execute(
        work, int(sys.argv[2]), code, driver(), "healthy", list(cases(rejoin.frozen()))
    )
