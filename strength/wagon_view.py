"""Offline paired view of the already measured 1A itineraries."""

import json
import sys
from pathlib import Path

from .adventure import wagon_report as evidence
from .adventure.chain_catalog import require
from .storage import ROOT

PAGE = ROOT / "docs/weight-preview/wagon.html"
TEMPLATE = ROOT / "strength/weight-preview/wagon.html"


def model(folder=evidence.PUBLIC):
    book = evidence.public(folder)
    data = {}
    keys = ["n", *evidence.NUM]
    for file in ("teams", "paired"):
        for row in evidence.prior.data(folder / (file + ".csv")):
            key = "/".join(row[k] for k in ("arm", "level", "grid", "part"))
            group = data.setdefault(key, {})
            if file == "teams":
                team = row["side"]
                require(team not in group, "duplicate party")
                group[team] = [int(row[k]) for k in keys]
            else:
                require(
                    set(group) == {"full", "ref"} and group["full"][0] == group["ref"][0] == int(row["n"]),
                    "not a paired comparison",
                )
                for k in ("cargo", "escort", "total"):
                    require(
                        int(row[k + "Net"]) == group["full"][keys.index(k)] - group["ref"][keys.index(k)],
                        "margin drift",
                    )
                group["paired"] = [int(row[k]) for k in ("gain", "loss", "low", "high")]
    require(
        len(data) == 12 * len(evidence.ARMS) and all("paired" in t for t in data.values()), "incomplete route"
    )
    return {"primary": book["primary"], "keys": keys, "cases": data}


def render():
    template = TEMPLATE.read_text()
    require(template.count("@@DATA@@") == 1, "missing data section")
    return template.replace("@@DATA@@", json.dumps(model(), separators=(",", ":"))).encode()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(render() == PAGE.read_bytes(), "rebuild the wagon view")
