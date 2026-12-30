"""Hold the map and roster constant. Do not select openings by observed outcomes."""

import sys
from pathlib import Path

from . import rejoin
from . import soul_gates as door
from . import vault_ready as base
from .chain_catalog import require
from .validation import digest

PLANS = {
    "hold": (None, None, 0, "hidden"),
    "local": ("local", None, 0, "hidden"),
    "open": ("local", None, 0, "open"),
    "briefed": ("blocked", "briefed", 0, "hidden"),
    "discovered": ("blocked", "discovered", 0, "hidden"),
    "two-slots": ("local", None, 4, "hidden"),
}
PARENT = "53dbe37fa5c729d4ef0c1022116ffafd727d869a38fc14fa765232db46323891"
FIRST = 741001
N = 16


def cases(records):
    require(
        len(
            {
                digest(
                    {
                        n: z
                        for n, z in v["q"].items()
                        if n not in ("level", "seed", "lane", "detail")
                    }
                )
                for v in records.values()
            }
        )
        == 1,
        "different inputs",
    )
    for arm, (exile, notice, boost, shield) in PLANS.items():
        for level in (9, 10):
            for seed in range(FIRST, FIRST + N):
                for lane in ("square", "alternating"):
                    require((level, seed, lane) not in records, "overlap")
                    recipe = door.request(records[level, 1, lane]["q"] | {"seed": seed})
                    yield recipe | {
                        "arm": arm,
                        "exile": exile,
                        "notice": notice,
                        "boost": boost,
                        "omit": "rogue",
                        "shield": shield,
                        "white": "fight",
                        "quietClock": False,
                        "passKey": True,
                        "coach": False,
                        "lower": True,
                        "moveAid": True,
                    }


def driver():
    return base.driver()


def build(root):
    p = root / "vault" / PARENT
    if not p.exists():
        p = base.build(root)
    require(p.name == PARENT, "wrong decision")
    return p


if __name__ == "__main__":
    root = Path(sys.argv[1])
    p = build(root)
    print(p.name, digest(driver()), flush=True)
    rejoin.execute(
        root, int(sys.argv[2]), p, driver(), "fresh", list(cases(rejoin.frozen()))
    )
