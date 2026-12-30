"""Render the local 1A split comparison from audited whole routes."""

import json
import sys
from pathlib import Path

from .adventure import convoy_report as report
from .adventure.chain_catalog import require
from .storage import ROOT

PAGE = ROOT / "docs/weight-preview/convoy.html"
TEMPLATE = ROOT / "strength/weight-preview/convoy.html"
ITEMS = (
    "split",
    "cargo",
    "escort",
    "open",
    "cargoUnknown",
    "rescued8",
    "seatSafe",
    "otherSafe",
    "dead",
    "unknown",
    "parley",
    "h8",
    "chose_wizard",
    "chose_cleric",
    "chose_warlock",
    "chose_rogue",
    "chose_deliver",
    "chose_pursue",
    "chose_regroup",
    "chose_lost",
)


def model(folder=report.PUBLIC):
    meta = report.public(folder)
    cells = {}
    for name in ("teams", "paired"):
        for r in report.read(folder / (name + ".csv")):
            key = "/".join(r[k] for k in ("source", "grid", "level", "part"))
            chart = cells.setdefault(key, {}).setdefault(r["model"], {})
            if name == "paired":
                require("net" not in chart, "duplicate gap")
                chart.update(
                    {
                        key: float(r[key])
                        for key in (
                            "full",
                            "ref",
                            "net",
                            "low",
                            "high",
                            "cargo",
                            "escort",
                            "safe",
                            "own",
                            "others",
                            "different",
                            "bothSplit",
                            "n",
                        )
                    }
                )
            else:
                label = "t" if r["side"] == "full" else "r"
                require(label not in chart, "repeated group")
                chart[label] = [int(r[k]) for k in ITEMS]
    for cell in cells.values():
        require(set(cell) == set(meta["models"]), "missing arm")
        for values in cell.values():
            require(
                values["net"] == values["full"] - values["ref"] == values["cargo"] + values["escort"]
                and values["low"] <= values["net"] <= values["high"],
                "mixed conditions",
            )
            for group in ("t", "r"):
                p = dict(zip(ITEMS, values[group], strict=True))
                require(
                    p["seatSafe"] + p["otherSafe"] + p["dead"] + p["unknown"] == 4 * values["n"],
                    "missing people",
                )
    require(len(cells) == 24, "incomplete profiles")
    return {"fields": ITEMS, "primary": meta["primary"], "cells": cells}


def render():
    s = TEMPLATE.read_text()
    require(s.count("@@REPLAY@@") == 1, "wrong template")
    return s.replace("@@REPLAY@@", json.dumps(model(), separators=(",", ":"))).encode()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(render() == PAGE.read_bytes(), "rebuild convoy comparison")
