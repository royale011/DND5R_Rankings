"""A local inspection of three decisions and two clocks. No live score controls."""

import json
import sys
from pathlib import Path

from .adventure import approach_first as first
from .adventure import approach_formation as formation
from .adventure import approach_report as report
from .adventure import approach_trigger as trigger
from .adventure.chain_catalog import require
from .storage import ROOT

PAGE = ROOT / "docs/weight-preview/approach.html"
TEMPLATE = ROOT / "strength/weight-preview/approach.html"


def model(folder=report.PUBLIC):
    meta = report.public(folder)
    data = {}
    for section in ("paired", "parties", "windows"):
        for x in report.read(folder / (section + ".csv")):
            if x.get("part", "all") != "all":
                continue
            label = "/".join(x[k] for k in ("source", "level", "grid"))
            part = data.setdefault(label, {})
            if section == "paired":
                values = part.setdefault("gaps", {})
                fields = ("net", "low", "high", "safe", "full", "ref", "n")
                key = x["model"]
            else:
                key = x["model"]
                values = part.setdefault(x["side"], {}).setdefault(key, {})
                if section == "windows":
                    fields = ("look", "signed", "entered", "release", "safeAt")
                    key = x["hours"]
                else:
                    fields = (
                        "split",
                        "escort",
                        "open",
                        "dead",
                        "safe",
                        "unknown",
                        "reported",
                        "overdue",
                        "h8",
                        "parley",
                    )
                    key = "whole"
            require(key not in values, "duplicate view")
            values[key] = {k: float(x[k]) for k in fields}
    encounters = {}
    for r in report.read(folder / "contact.csv"):
        if r["side"] != "all":
            continue
        encounters.setdefault(r["grid"], {})[r["mode"]] = {
            k: int(r[k]) for k in ("n", "early", "injured", "down", "shield")
        }
    require(
        len(data) == 8
        and all(
            len(q["gaps"]) == len(meta["scenarios"])
            and all(len(q[s]) == 3 and all(len(v) == 8 for v in q[s].values()) for s in ("full", "ref"))
            for q in data.values()
        )
        and len(encounters) == 2
        and all(len(m) == 6 for m in encounters.values()),
        "incomplete clocks",
    )
    first.public(folder)
    trigger.public(folder)
    formation.public(folder)
    cohort = {}
    for row in report.read(folder / "cycle-check.csv"):
        group = cohort.setdefault(row["grid"], {})
        key = row["mode"] + row["cycle"]
        require(
            key not in group and int(row["n"]) == encounters[row["grid"]]["camp"]["n"],
            "different deployment group",
        )
        group[key] = {
            k: int(row[k])
            for k in (
                "n",
                "aidUp",
                "readyUp",
                "prepared",
                "released",
                "held",
                "lost",
                "incapacitated",
                "gain",
                "loss",
                "downAgain",
                "clericFront",
            )
        }
    require(len(cohort) == 2 and all(len(q) == 6 for q in cohort.values()), "incomplete deployments")
    return {"cells": data, "primary": meta["primary"], "posts": encounters, "positions": cohort}


def render():
    t = TEMPLATE.read_text()
    require(t.count("@@PANEL@@") == 1, "missing data")
    return t.replace("@@PANEL@@", json.dumps(model(), separators=(",", ":"))).encode()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(render() == PAGE.read_bytes(), "stale clock page")
