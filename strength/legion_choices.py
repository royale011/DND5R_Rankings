"""Display the returning cohort and conditional gate outcomes with separate denominators."""

import json
import sys
from fractions import Fraction
from pathlib import Path

from .adventure import legion_after as late
from .adventure import legion_handover as gate
from .adventure import legion_results as initial
from .adventure.captive_report import data
from .adventure.chain_catalog import require
from .storage import ROOT

SOURCE = ROOT / "strength/weight-preview/legion.html"
PAGE = ROOT / "docs/weight-preview/legion.html"


def values():
    totals = {
        "/".join((r["garrison"], r["strategy"])): {
            k: int(r[k])
            for k in (
                "entered",
                "complete",
                "passed",
                "dead",
                "falling",
                "down",
                "link",
                "spent",
                "ranks",
                "starts",
            )
        }
        for r in data(initial.PUBLIC / "conditions.csv")
        if r["batch"] == "all"
    }
    ways = {
        "/".join((r["garrison"], r["seed"], r["action"])): {
            k: float(Fraction(r[k]))
            for k in ("complete", "passed", "slots", "ranks", "elapsed", "newDrop")
        }
        for r in data(gate.PUBLIC / "mass.csv")
    }
    groups = {x["cohort"]: int(x["starts"]) for x in data(late.PUBLIC / "limits.csv")}
    require(
        len(totals) == 14
        and len(ways) == 18
        and sum(groups.values()) == 57
        and all(
            row["entered"] == 71 and row["starts"] == 128 for row in totals.values()
        ),
        "wrong populations",
    )
    return {"totals": totals, "ways": ways, "groups": groups}


def render(source=SOURCE):
    raw = source.read_text()
    require(raw.count("@@LEGION@@") == 1, "template")
    return raw.replace(
        "@@LEGION@@", json.dumps(values(), sort_keys=True, separators=(",", ":"))
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        require(PAGE.read_bytes() == render(), "stale page")
    else:
        Path(sys.argv[1]).write_bytes(render())
