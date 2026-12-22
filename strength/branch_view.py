"""Render only the checked 1A counts; no online calls, no score changes."""

import json
import sys
from fractions import Fraction as F
from pathlib import Path

from strength.storage import ROOT

from .adventure import branch_formation as formation
from .adventure import branch_report as report
from .adventure.chain_catalog import require

PAGE = ROOT / "docs/weight-preview/branches.html"
TEMPLATE = ROOT / "strength/weight-preview/branches.html"


def model():
    header = formation.public()

    def rows(name, parts, fields, count, cohort=None):
        result = {}
        data = (
            formation.read_table(formation.PUBLIC / "result.csv")
            if name == "return"
            else report.read(name)
        )
        for row in data:
            if cohort and row["group"] != cohort:
                continue
            k = "/".join(row[s] for s in parts.split())
            require(k not in result, "duplicate condition")
            result[k] = {
                f: float(F(row[f])) if row[f] else None for f in fields.split()
            }
        require(len(result) == count, "incomplete comparison")
        return result

    key = "level grid site copies"
    cells = "level grid group"
    return {
        "primary": header["primary"],
        "base": rows(
            "openings",
            cells,
            "n confirmed low high observedLow observedHigh csLow csHigh full_lost ref_lost full_cargo ref_cargo full_hostage ref_hostage full_dead ref_dead maxUnsettled maxError",
            48,
        ),
        "pilot": rows(
            "pilots",
            key,
            "copies eligible one both base calls gap se ratio limitRatio",
            48,
            "pilot",
        ),
        "other": rows("equal_cost", key, "openings calls gap se capped", 48),
        "cpu": rows("cost", key, "ideal mean", 36, "pilot"),
        "returns": rows(
            "return",
            "level grid strategy",
            "gap full_hostage ref_hostage full_dead ref_dead full_opportunities ref_opportunities",
            12,
            "validation",
        ),
        "validation": rows(
            "followup",
            cells,
            "n single both before beforeSE confirmed se base calls current ideal limitRatio meter",
            6,
        ),
    }


def render():
    content = TEMPLATE.read_text()
    require(content.count("@@DATA@@") == 1, "bad template")
    return content.replace(
        "@@DATA@@", json.dumps(model(), separators=(",", ":"))
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(PAGE.read_bytes() == render(), "stale continuation panel")
