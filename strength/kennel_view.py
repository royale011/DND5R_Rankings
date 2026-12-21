"""A small offline comparison. Keep fixed event counts and conditional expectations separate."""

import json
import sys
from fractions import Fraction
from pathlib import Path

from .adventure import kennel_report as report
from .adventure.chain_catalog import require
from .storage import ROOT

PAGE = ROOT / "docs/weight-preview/kennel.html"
TEMPLATE = ROOT / "strength/weight-preview/kennel.html"


def model(root=report.PUBLIC):
    meta = report.public(root)

    def take(name, fields, **filters):
        cells = {}
        for r in report.read(root / (name + ".csv")):
            if not all(r[k] == v for k, v in filters.items()):
                continue
            key = r["grid"] + "/" + r["arm"]
            require(key not in cells, "duplicate condition")
            cells[key] = {k: float(Fraction(r[k])) for k in fields}
        return cells

    raw = take(
        "summary",
        (
            "n",
            "fight",
            "freed",
            "free",
            "control",
            "provoked",
            "hits",
            "nobody",
            "open",
            "back",
            "breaks",
            "guardKilled",
        ),
        side="both",
        case="both",
    )
    tree = take(
        "expected", ("n", "provoked", "breaks", "joint", "new", "already", "free", "control", "fight", "open")
    )
    require(len(raw) == 32 and len(tree) == 16 and all(k in raw for k in tree), "incomplete view")
    rooms = {}
    for g in ("square", "alternating"):
        rooms[g] = [
            sum(int(r["called"]) == i and r["grid"] == g for r in report.read(root / "visitors.csv"))
            for i in (1, 2, 3, 4)
        ]
    return {"primary": meta["primary"], "raw": raw, "tree": tree, "rooms": rooms}


def render():
    s = TEMPLATE.read_text()
    require(s.count("@@DATA@@") == 1, "bad template")
    return s.replace("@@DATA@@", json.dumps(model(), separators=(",", ":"))).encode()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(PAGE.read_bytes() == render(), "changed page")
