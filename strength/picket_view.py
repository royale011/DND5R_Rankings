"""Offline companion for the H2 evidence tables."""

import json
import sys
from pathlib import Path

from .adventure import picket_report as report
from .adventure.chain_catalog import require
from .storage import ROOT

TEMPLATE = ROOT / "strength/weight-preview/picket.html"
PAGE = ROOT / "docs/weight-preview/picket.html"


def model(root=report.PUBLIC):
    m = report.public(root)
    cells = {}
    for r in report.read(root / "summary.csv"):
        if r["side"] not in ("full", "ref", "all"):
            continue
        row = cells.setdefault("/".join(r[k] for k in ("grid", "case", "style")), {})
        require(r["side"] not in row, "duplicate arm")
        row[r["side"]] = {
            k: int(r[k])
            for k in (
                "n",
                "control",
                "out",
                "saw",
                "window",
                "follow",
                "shot",
                "kill",
                "stillReleased",
                "wolf",
                "rally",
                "lost",
                "open",
                "dead",
                "zero",
                "reason_care",
                "reason_noTurn",
                "reason_light",
            )
        }
    for r in report.read(root / "paired.csv"):
        arm = cells["/".join(r[k] for k in ("grid", "case", "style"))]
        arm["pair"] = {
            k: int(r[k])
            for k in (
                "n",
                "sameDriver",
                "fullOnly",
                "refOnly",
                "controlFull",
                "controlRef",
                "controlDelta",
                "wolfFull",
                "wolfRef",
                "openFull",
                "openRef",
            )
        }
    require(
        len(cells) == 144 and all(set(c) == {"pair", "all", "full", "ref"} for c in cells.values()),
        "incomplete inspection",
    )
    return {"cells": cells, "primary": m["primary"]}


def render():
    t = TEMPLATE.read_text()
    require(t.count("@@PANEL@@") == 1, "bad template")
    return t.replace("@@PANEL@@", json.dumps(model(), separators=(",", ":"))).encode()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(PAGE.read_bytes() == render(), "stale checkpoint")
