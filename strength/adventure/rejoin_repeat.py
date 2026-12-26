"""Reopen a second paid attempt only if there really was one after a first Help."""

import json
import sys
from pathlib import Path

from . import rejoin
from . import rejoin_first as previous
from .chain_catalog import require
from .grid_policy import MODES
from .validation import digest


def driver():
    s = previous.driver()
    mark = "    const start=a.own.state.hp;"
    require(s.count(mark) == 1, "wrong retry")
    return s.replace(
        mark,
        """    if(phase.aided&&phase.attempts.length&&id===W&&p.view(A).own.state.hp>0&&
       p.view(A).visible.at===name+'-rim'&&!a.visible.enemies.some(z=>!z.down||z.unstable)){
        select(p,A,'coach',{target:W,gate:name});
    }
"""
        + mark,
    )


def offered(v):
    return any(x.get("aided") and len(x["attempts"]) > 1 for x in v["phases"])


def cases(prior):
    active = {k[:2] for k, v in prior.items() if offered(v)}
    require(
        len(prior) == 256 and all((*k, m) in prior for k in active for m in MODES),
        "incomplete baseline",
    )
    for k in sorted(active):
        for m in MODES:
            yield prior[(*k, m)]["q"] | {"again": True}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = previous.build(root)
    print(code.name, digest(driver()), flush=True)
    base = {}
    for q in previous.cases(rejoin.frozen()):
        v = json.loads((root / "cooperate" / (digest(q) + ".json")).read_bytes())
        require(
            v["q"] == q
            and v["driver"] == digest(previous.driver())
            and v["code"] == code.name,
            "invalid control",
        )
        base[q["level"], q["seed"], q["lane"]] = v
    rejoin.execute(root, int(sys.argv[2]), code, driver(), "again", list(cases(base)))
