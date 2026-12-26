"""Select only measured arms with shared baselines; do not extrapolate to ranking scores."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from .adventure.captive_report import data
from .adventure.chain_catalog import require
from .adventure.horizon_report import PUBLIC
from .storage import ROOT

SOURCE = ROOT / "strength/weight-preview/horizon.html"
PAGE = ROOT / "docs/weight-preview/horizon.html"


def values(folder=PUBLIC):
    opening = {}
    for s in data(folder / "summary.csv"):
        k = "/".join(s[x] for x in ("mode", "part", "plan"))
        require(
            k not in opening and int(s["full"]) <= int(s["passed"]) <= int(s["n"]),
            "bad comparison",
        )
        opening[k] = {
            x: int(s[x])
            for x in (
                "n",
                "full",
                "dead",
                "passed",
                "both",
                "allUp",
                "stable",
                "gain",
                "loss",
                "paid",
                "away",
                "later",
                "triggered",
                "immediate",
                "caught",
            )
        }
    later = {}
    for s in data(folder / "windows.csv"):
        k = "/".join(s[x] for x in ("mode", "part", "plan", "window"))
        require(
            k not in later
            and int(s["bothStanding"]) <= int(s["complete"]) <= int(s["firstFull"]),
            "bad task",
        )
        later[k] = {
            x: int(s[x])
            for x in (
                "n",
                "firstFull",
                "engaged",
                "complete",
                "bothStanding",
                "fell",
                "spentHD",
                "remaining",
            )
        }
    keys = defaultdict(Counter)
    for s in data(folder / "access.csv"):
        if s["test"] != "assemble":
            continue
        k = "/".join(s[x] for x in ("mode", "plan", "investigate"))
        z = keys[k]
        z.update(
            {
                "n": 1,
                "checked": int(s["checked"]),
                "short": int(s["status"] == "short"),
                "sheltered": int(s["status"] == "sheltered"),
            }
        )
    require(
        len(opening) == 66
        and len(later) == 48
        and len(keys) == 8
        and all(
            z["n"] == 16 and z["short"] + z["sheltered"] == z["checked"]
            for z in keys.values()
        ),
        "unpaired selector",
    )
    return {"open": opening, "after": later, "keys": dict(keys)}


def render(source=SOURCE, folder=PUBLIC):
    t = source.read_text()
    require(t.count("@@HORIZON@@") == 1, "missing data block")
    return t.replace(
        "@@HORIZON@@", json.dumps(values(folder), sort_keys=True, separators=(",", ":"))
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        require(PAGE.read_bytes() == render(), "stale page")
    else:
        Path(sys.argv[1]).write_bytes(render())
