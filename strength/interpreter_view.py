"""Compact, offline comparisons across matched environments. No public score updates."""

import argparse
import csv
import gzip
import json
from pathlib import Path

from .adventure import interpret_report as report
from .adventure import patrol_review as station
from .adventure.chain_catalog import require
from .lifeline_view import labels
from .storage import ROOT

UI = Path(__file__).parent / "weight-preview/interpreter.html"
PAGE = ROOT / "docs/weight-preview/interpreter.html"
COLS = [
    "n",
    "team",
    "dead",
    "patrol",
    "patrolDead",
    "ezSafe",
    "full",
    "joined",
    "sent",
    "relayed",
    "ezAboard",
    "teamNet",
    "patrolNet",
    "ezSafeNet",
    "joinedNet",
    "personal",
    "others",
    "ownActions",
    "ownOK",
    "ownMind",
    "ownWind",
    "uses",
    "raised",
    "activation",
    "unusedSetup",
    "answer",
    "nod",
    "personalNet",
    "othersNet",
    "entered",
    "differentReach",
    "changed",
    "lostDeal",
    "newDeal",
]
SHEETS = {
    "languages": 512,
    "assignments": 1024,
    "random": 64,
    "roster": 2192,
    "tools": 208,
    "recovery": 16,
    "station": 4384,
}


def model(folder=report.PUBLIC):
    info = report.public(folder)
    require(not info["rankEligible"] and info["primary"] == "square", "check new ruling before refreshing")
    station.public(folder / "station")
    names = labels()
    data = {}
    menu = {}
    for sheet, n in SHEETS.items():
        p = (folder / "station" if sheet == "station" else folder) / (sheet + ".csv")
        opener = open if p.exists() else gzip.open
        table = data.setdefault("assignments" if sheet == "random" else sheet, {})
        with opener(p if p.exists() else p.with_suffix(".csv.gz"), "rt", encoding="utf-8-sig") as stream:
            records = list(csv.DictReader(stream))
        require(len(records) == n, "incomplete sheet")
        for row in records:
            key = row["identity"]
            variant = row.get("variant", "")
            id = key + "@" + variant
            name, _, source = names[key]
            title = name.removesuffix("总评") + (" · " + variant if variant not in ("", "default") else "")
            if "/" in key and not key.startswith("build:"):
                title += " · " + source
            menu[id] = title
            arm = row["arm"] + ("-roll" if sheet == "random" else "")
            entries = table.setdefault(id, {}).setdefault(row["mode"], {})
            require(arm not in entries, "duplicate role")
            values = [
                (float(row[x]) if sheet == "random" else int(row[x])) if x in row else None for x in COLS
            ]
            entries[arm] = values
    return {"names": menu, "cols": COLS, "sheets": data}


def render(folder=report.PUBLIC):
    text = UI.read_text()
    require(text.count("@@RESULT@@") == 1, "missing UI data slot")
    return text.replace(
        "@@RESULT@@",
        json.dumps(model(folder), ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c"),
    ).encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    content = render()
    if args.output:
        args.output.write_bytes(content)
    else:
        require(content == PAGE.read_bytes(), "rebuild interpreter comparison")
    print(len(content))
