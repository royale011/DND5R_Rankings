"""Offline comparison of measured tactical paths, without interpolation."""

import json
import sys
from pathlib import Path

from .adventure import truce_report as report
from .adventure.captive_report import data
from .adventure.chain_catalog import require
from .storage import ROOT

TEMPLATE = ROOT / "strength/weight-preview/parley.html"
PAGE = ROOT / "docs/weight-preview/parley.html"
PROFILES = (
    "assured",
    "promise",
    "volley",
    "half",
    "clear",
    "first",
    "second",
    "wait",
    "wait-half",
    "wait-brief",
    "dodge",
)
FIELDS = (
    "n",
    "inLab",
    "offered",
    "danger",
    "preferredFlight",
    "checks",
    "trusted",
    "heard",
    "rescued",
    "relay",
    "followup",
    "complete",
    "rogue",
    "deathsAtCut",
    "downAtCut",
    "read",
    "bothViaBooks",
    "secondShots",
)


def bundle(folder=report.PUBLIC):
    report.verify(folder)
    result = {}
    for r in data(folder / "outcomes.csv"):
        name = r["condition"]
        if name not in PROFILES and not name.startswith(("assured-", "clear-")):
            continue
        d = result.setdefault(r["batch"], {}).setdefault(name, {})
        path = r["tactic"]
        require(path not in d, "duplicate")
        row = {k: int(r[k]) for k in FIELDS}
        require(
            row["complete"] <= row["followup"] <= row["inLab"] <= row["n"]
            and row["heard"]
            <= row["trusted"]
            <= row["checks"]
            <= row["offered"]
            <= row["inLab"],
            "unmatched denominator",
        )
        d[path] = row
    require(
        set(result) == {"both", "A", "B", "L9", "L10"}
        and all(
            len(v) == 17
            and all(set(g) == {"chase", "defend-chase"} for g in v.values())
            for v in result.values()
        ),
        "missing variant",
    )
    return result


def render():
    s = TEMPLATE.read_text()
    require(s.count("@@DATA@@") == 1, "marker")
    return s.replace(
        "@@DATA@@", json.dumps(bundle(), sort_keys=True, separators=(",", ":"))
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        require(PAGE.read_bytes() == render(), "stale preview")
    else:
        Path(sys.argv[1]).write_bytes(render())
