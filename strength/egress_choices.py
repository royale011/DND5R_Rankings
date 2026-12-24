"""Offline display of room comparisons. Only the separate receipt tables can show points."""

import json
import sys
from pathlib import Path

from .adventure import museum_egress as report
from .adventure.captive_report import data
from .adventure.chain_catalog import require
from .storage import ROOT

SOURCE = ROOT / "strength/weight-preview/egress.html"
PAGE = ROOT / "docs/weight-preview/egress.html"
TITLES = (
    "opening",
    "rig",
    "got",
    "otherSide",
    "street",
    "paired",
    "ready13",
    "shot12",
    "drop",
)


def render(folder=report.PUBLIC):
    vals = {}
    for row in data(folder / "conditions.csv"):
        name = "|".join(
            row[k] for k in ("team", "method", "stock", "mode", "batch", "seat")
        )
        require(name not in vals, "repeated control")
        vals[name] = [int(row[k]) for k in TITLES]
    require(len(vals) == 2400, "missing controls")
    records = []
    for route in ("deliveries", "window"):
        rows = data(folder / (route + ".csv"))
        require(all(not x["total"] and not x["free"] for x in rows), "unsettled party")
        records.append([len(rows), sum(x["handoff"] == "75" for x in rows)])
    doc = SOURCE.read_text()
    require(doc.count("@@ROOF@@") == 1, "template")
    return doc.replace(
        "@@ROOF@@",
        json.dumps(
            dict(cells=vals, counts=records), sort_keys=True, separators=(",", ":")
        ),
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        require(PAGE.read_bytes() == render(), "stale route display")
    else:
        Path(sys.argv[1]).write_bytes(render())
