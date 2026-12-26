"""A prospective rule on a deterministic slice plus explicitly marked diagnostic openings."""

import sys
from pathlib import Path

from . import rejoin as master
from . import rejoin_boost, rejoin_field
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "afdde849fdd0345799c617f341b7c83f6f18acc4d50e69b8191d50fa4e11c69c"
# Keep symptomatic cases outside the arithmetic of the four level/batch strata.
PROBES = {(9, 23), (9, 310021), (10, 310021), (10, 27)}


def build(root):
    path = root / "vault" / PARENT
    if not path.exists():
        path = rejoin_field.build(root)
    require(path.name == PARENT, "unexpected first aid rules")
    f = opened(path)
    anchor = "        if(healing)return healing;"
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            (
                anchor,
                anchor
                + """
        if(wounded&&seen.length&&v.own.state.slots[1]===0&&v.own.state.slots[0]>1){
          const lower=a.find(is('cast-healing-word',{target:wounded,route:'slot',rank:1}));
          if(lower)return lower;
        }""",
            )
        ],
    )
    return seal(root / "vault", f)


def driver():
    return rejoin_field.driver()


def cases(records):
    for v in records.values():
        q = v["q"]
        unit = (q["level"], q["seed"])
        if q["seed"] % 4 and unit not in PROBES:
            continue
        for rank, omit in ((0, "none"), *rejoin_boost.ROUTES):
            yield q | {
                "white": "fight",
                "passKey": True,
                "quietClock": False,
                "coach": False,
                "boost": rank,
                "omit": omit,
                "lower": True,
                "subset": "spot" if q["seed"] % 4 else "stride",
            }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    jobs = list(cases(master.frozen()))
    master.execute(root, int(sys.argv[2]), code, driver(), "reserve", jobs)
