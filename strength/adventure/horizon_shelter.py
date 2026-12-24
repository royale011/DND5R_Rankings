"""Partial route for returning via earned keys, never borrowing from the receivers."""

import sys
from pathlib import Path

from . import horizon_exile as previous
from . import horizon_tail as next_day
from . import horizon_ward as ward
from . import rejoin
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

HERE = Path(__file__).parent


def build(root):
    p = root / "vault" / next_day.PARENT
    if not p.exists():
        p = previous.build(root)
    require(p.name == next_day.PARENT, "changed local control")
    f = opened(p)
    anchor = "      assessed:knownStatus(actorId),"
    change(
        f,
        "doomvault.mjs",
        [
            (
                anchor,
                """      localKeys:able(actorId)?hereKeys(actorId).filter(k=>position(k.id).holder===null).map(k=>k.id):[],
      ownKeys:gates.owned(actorId),
"""
                + anchor,
            )
        ],
    )
    file = "doomvault_approach_policy.mjs"
    anchor = "  if(phase!==3)return 'new danger at stone';"
    change(f, file, [(anchor, anchor + "\n  keepSpare(p);")])
    f[file] += b"\n" + (HERE / "horizon_shelter.js.inc").read_bytes()
    return seal(root / "vault", f)


def driver():
    s = previous.driver().replace(
        "fallenWindow,reachLaboratory,", "getHome,fallenWindow,reachLaboratory,"
    )
    return s.replace(" return {q,banish,", " const initial={q,banish,").replace(
        "rankEligible:false};",
        """rankEligible:false};
 const home=getHome(day,p);
 return {q,home,initial,rankEligible:false};
""",
    )


def cases(records):
    for q in ward.cases(records, ["keep"]):
        if q["seed"] % 8:
            continue
        for choice in ("keep", "banish-local"):
            yield q | {
                "arm": choice,
                "exile": "local" if choice == "banish-local" else None,
            }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    rejoin.execute(
        root, int(sys.argv[2]), code, driver(), "shelter", list(cases(rejoin.frozen()))
    )
