"""Offline, paired evidence for the last five feet. No interpolated rating."""

import json
import sys
from pathlib import Path

from .adventure import well_home as home
from .adventure import well_paired as report
from .adventure import well_reserve as slot
from .adventure.chain_catalog import require
from .storage import ROOT

FOLDER = report.main.PUBLIC
TEMPLATE = ROOT / "strength/weight-preview/well.html"
PAGE = ROOT / "docs/weight-preview/well.html"


def records(name):
    return report.main.lane_results.initial.old.read(FOLDER / (name + ".csv"))


def model():
    state = home.public()
    data = {}
    for source, file in (("current", "current"), ("before", "summary")):
        for r in records(file):
            if r["arm"] not in report.ARMS:
                continue
            key = "/".join([source, *[r[k] for k in ("panel", "part", "grid", "level", "arm", "side")]])
            require(key not in data, "duplicate panel")
            data[key] = [
                int(r[k])
                for k in (
                    "n",
                    "delivered",
                    "open",
                    "contact",
                    "guard",
                    "rose",
                    "falls",
                    "downed",
                    "knocked",
                    "landHit",
                    "addedFailure",
                    "feather",
                    "helpStart",
                    "aid",
                    "safe",
                    "dead",
                    "missing",
                )
            ]
            require(sum(data[key][-3:]) == 4 * data[key][0], "lost companion")
    space = {}
    for r in records("space"):
        k = "/".join(r[v] for v in ("panel", "grid", "level", "side"))
        require(k not in space, "repeated layout")
        space[k] = [
            int(r[v]) for v in ("n", "atRoad", "startH6", "inH6", "reachesZero", "moves", "attacks", "melee")
        ]
    require(len(data) == 768 and len(space) == 16, "missing panels")
    slot.public()
    slots = {}
    for r in records("slots"):
        k = "/".join(r[f] for f in ("panel", "part", "grid", "level", "arm"))
        require(k not in slots, "repeated slot choice")
        slots[k] = [int(r[f]) for f in ("n", "answered", "reached", "available", "wellFall", "delivered")]
        if r["arm"] == "spend":
            group = "current/" + k.removesuffix("/spend") + "/exit/full"
            require(data[group][1] == slots[k][-1], "changed main outcome")
    require(len(slots) == 48, "missing preparation choices")
    return {"primary": state["primary"], "teams": data, "space": space, "slots": slots}


def render():
    base = TEMPLATE.read_text()
    require(base.count("@@DATA@@") == 1, "placeholder")
    return base.replace("@@DATA@@", json.dumps(model(), separators=(",", ":"))).encode()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(render() == PAGE.read_bytes(), "regenerate well page")
