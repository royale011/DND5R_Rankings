"""Generate an offline viewer for measured pairs only. No interpolation."""

import json
import sys
from fractions import Fraction
from pathlib import Path

from .adventure import captive_report as report
from .adventure import captive_resource as cost
from .adventure.chain_catalog import require
from .storage import ROOT

PAGE = ROOT / "docs/weight-preview/captive.html"
TEMPLATE = ROOT / "strength/weight-preview/captive.html"
FIELDS = (
    "n",
    "roadWin",
    "ko",
    "custody",
    "informed",
    "agreed",
    "crossed",
    "caught",
    "pit",
    "pitDamage",
    "bolted",
    "reinforced",
    "h6Loss",
    "reachedH8",
    "delivered",
    "open",
    "dead",
    "safe",
    "missing",
    "seatSafe",
    "otherSafe",
)


def model():
    state = cost.public()
    cases = {}
    for file in ("teams", "runner-teams", "group-teams"):
        for row in report.data(report.PUBLIC / (file + ".csv")):
            key = "/".join(row[k] for k in ("arm", "level", "grid", "part"))
            t = cases.setdefault(key, {})
            counts = [int(row[k]) for k in FIELDS]
            require(t.setdefault(row["side"], counts) == counts, "outcomes differ")
    for file in ("paired", "runner-paired", "group-paired"):
        for row in report.data(report.PUBLIC / (file + ".csv")):
            key = "/".join(row[k] for k in ("arm", "level", "grid", "part"))
            info = [int(row[k]) for k in ("gain", "loss", "low", "high")]
            t = cases[key]
            require(
                t.setdefault("paired", info) == info
                and t["full"][0] == t["ref"][0] == int(row["n"])
                and t["full"][FIELDS.index("delivered")] - t["ref"][FIELDS.index("delivered")]
                == info[0] - info[1],
                "unmatched delivery",
            )
    require(
        len(cases) == 264 and all(set(t) == {"full", "ref", "paired"} for t in cases.values()),
        "missing choices",
    )
    guards = {
        r["side"] + "/" + r["level"] + "/" + r["approach"]: format(float(Fraction(r["surprised3"])), ".2%")
        for r in report.data(report.PUBLIC / "sentries.csv")
    }
    spells = {
        r["grid"] + "/" + r["level"] + "/" + r["arm"]: [
            int(r[k])
            for k in (
                "n",
                "changed",
                "slotDelta",
                "delivered",
                "conserved",
                "deadDelta",
                "safeDelta",
                "missingDelta",
            )
        ]
        for r in report.data(report.PUBLIC / "spells.csv")
    }
    require(len(spells) == 8 and len(guards) == 16, "missing controls")
    return {
        "spells": spells,
        "primary": state["primary"],
        "keys": list(FIELDS),
        "cases": cases,
        "guards": guards,
    }


def render():
    src = TEMPLATE.read_text()
    require(src.count("@@DATA@@") == 1, "template")
    return src.replace("@@DATA@@", json.dumps(model(), separators=(",", ":"))).encode()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(render() == PAGE.read_bytes(), "rebuild captive page")
