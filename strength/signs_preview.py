"""Independent disclosure controls on the weight page, outside its scoring model."""

import csv
import io
import json
from itertools import product
from pathlib import Path

from .adventure.field_profiles import require
from .adventure.live_pilot import sha

ROOT = (
    Path(__file__).resolve().parents[1]
    / "docs/work-notes/adventure-policy-evidence/signs-20261217"
)
CLASSES = ("Cleric", "Paladin", "Wizard", "Fighter", "Barbarian")
TACTICS = ("guard", "first", "triage")
DISCLOSURE = ("hit", "announced")


def dataset(folder=ROOT):
    index = json.loads((folder / "summary.json").read_bytes())
    require(
        index["rankEligible"] is False and index["formalScore"] is None,
        "not a disclosure comparison",
    )

    def records(sheet, who):
        name = f"fresh-{sheet}.csv"
        raw = (folder / name).read_bytes()
        require(sha(raw) == index["files"][name], "altered preview input")
        values = {}
        for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
            key = row["kit"], row["cost"], row["class"]
            require(
                key not in values and row["pairs"] == "128" and row["study"] == "fresh",
                "not a fresh pair",
            )
            for metric in ("task", "self", "allies"):
                require(
                    row[metric + "High"] == row[metric + "Low"], "unresolved interval"
                )
            values[key] = row
        require(
            set(values) == set(product(TACTICS, DISCLOSURE, who)), "missing comparison"
        )
        return values

    teams = records("teams", (*CLASSES, "Ref"))
    paired = records("net", CLASSES)
    panel = {}
    for (tactic, info, seat), row in paired.items():
        side = teams[tactic, info, seat]
        ref = teams[tactic, info, "Ref"]
        for field in ("taskLow", "selfLow", "alliesLow"):
            require(
                abs(float(side[field]) - float(ref[field]) - float(row[field]))
                < 0.000002,
                "unpaired disclosure outcome",
            )

        def detail(r):
            require(0 <= int(r["paid"]) <= int(r["shield"]), "unpaid Shield")
            return {
                "score": float(r["taskLow"]),
                "shield": int(r["shield"]),
                "spent": int(r["paid"]),
                "stops": int(r["pillar"]),
                "home": int(r["returned"]),
                "body": int(r["contained"]),
            }

        panel.setdefault(seat, {}).setdefault(tactic, {})[info] = {
            "team": detail(side),
            "ref": detail(ref),
            "net": float(row["taskLow"]),
            "own": float(row["selfLow"]),
            "peers": float(row["alliesLow"]),
        }
    return panel
