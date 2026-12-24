"""Offline display of room comparisons. Only the separate receipt tables can show points."""

import json
import sys
from pathlib import Path

from .adventure import museum_egress as report
from .adventure import night_report as night
from .adventure import ruling_report as rulings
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


def receipt_cells(folder):
    keys = (
        "seed",
        "pairs",
        "ref",
        "flight",
        "walk",
        "press",
        "hold",
        "strict",
        "normalOnly",
        "referenceOnly",
        "pressOnly",
        "refVsPress",
        "holdOnly",
        "refVsHold",
        "heldUp",
        "blockedByWest",
    )
    rows = []
    for r in data(folder / "teams.csv"):
        row = {k: int(r[k]) for k in keys}
        require(
            row["pairs"] == 128 and row["ref"] == row["walk"], "different comparison"
        )
        for name, pos, neg in (
            ("flight", "normalOnly", "referenceOnly"),
            ("press", "pressOnly", "refVsPress"),
            ("hold", "holdOnly", "refVsHold"),
        ):
            require(row[name] - row["ref"] == row[pos] - row[neg], "non-paired receipt")
        rows.append(dict(row, mode=r["mode"]))
    require(
        len(rows) == 16
        and {(x["mode"], x["seed"]) for x in rows}
        == {
            (m, s + i)
            for m in ("square", "alternating")
            for s in (29122310, 30122310)
            for i in range(4)
        },
        "incomplete comparison",
    )
    return rows


def new_cells(folder):
    cells = []
    for row in data(folder / "openings.csv"):
        cell = {k: int(v) for k, v in row.items() if k not in ("plan", "mode") and v}
        require(
            cell["handoff"]
            == cell["freeAmongReceived"] + cell["unresolvedAmongReceived"]
            <= cell["pairs"]
            == 128,
            "receipt",
        )
        cells.append(dict(cell, mode=row["mode"], plan=row["plan"]))
    require(
        len(cells) == 96
        and {(r["mode"], r["seed"], r["plan"]) for r in cells}
        == {
            (m, s + i, p)
            for m in ("square", "alternating")
            for s in (29122310, 30122310)
            for i in range(4)
            for p in night.panel.ARMS
        },
        "incomplete night",
    )
    return cells


def render(folder=report.PUBLIC, comparison=rulings.PUBLIC, after=night.PUBLIC):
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
            dict(
                cells=vals,
                counts=records,
                trials=receipt_cells(comparison),
                endings=new_cells(after),
            ),
            sort_keys=True,
            separators=(",", ":"),
        ),
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        require(PAGE.read_bytes() == render(), "stale route display")
    else:
        Path(sys.argv[1]).write_bytes(render())
