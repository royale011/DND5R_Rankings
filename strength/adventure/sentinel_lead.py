"""One fixed body instead of the next available one, holding the response clock constant."""

import sys
from pathlib import Path

from . import rejoin, sentinel_channel, sentinel_space, sentinel_watchers
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "f801006afedaa2983265ef510b099cd4690cadfac055921dad000c4f1ef09f5f"


def build(root):
    p = sentinel_watchers.build(root)
    require(p.name == PARENT, "different observers")
    f = opened(sentinel_space.amend(root, p))
    change(
        f,
        "doomvault_approach.mjs",
        [
            (
                "    for(const g of live)linkHost(g);",
                """    // Earliest action in this recorded watch. No selection by later damage.
    linkHost(live[0]);""",
            ),
            (
                "const rank=[3,4,5].find(x=>reserve[x-1]);",
                "const rank=(opt.proxy==='high'?[6,3,4,5]:[3,4,5]).find(x=>reserve[x-1]);",
            ),
            (
                "opt.proxy==='expend'&&targets.length>=3",
                "['expend','high'].includes(opt.proxy)&&targets.length>=3",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    return sentinel_space.driver(sentinel_watchers.driver())


def cases(inputs):
    multiple = {(q["lane"], q["retry"]) for q in sentinel_space.cases(inputs)}
    for q in sentinel_channel.cases(inputs):
        if q["proxy"] != "guard":
            continue
        if (q["lane"], q["retry"]) in multiple:
            yield q
            yield q | {"proxy": "expend"}
        yield q | {"proxy": "high"}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    rejoin.execute(
        root, int(sys.argv[2]), code, driver(), "single", list(cases(rejoin.frozen()))
    )
