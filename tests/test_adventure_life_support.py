"""Recompute paired counts from full-precision weights. No release grade."""

import json
import unittest
from collections import Counter
from pathlib import Path

from strength.adventure.validation import digest

PUBLIC = Path(__file__).resolve().parents[1] / "docs/work-notes/life-20261230"
LIFE = "Cleric/Life Domain/XPHB"


def read(name):
    return json.loads((PUBLIC / (name + ".json")).read_bytes())


def index(doc, key):
    data = {tuple(k): Counter(values) for *k, values in doc[key]}
    if len(data) != len(doc[key]):
        raise ValueError("duplicate result")
    return data


class Support(unittest.TestCase):
    def test_all_slots(self):
        record = read("triage")
        self.assertFalse(record["eligible"] or record["smoke"])
        profiles = record["profiles"]
        self.assertEqual(
            {role: len(values) for role, values in profiles.items()},
            {"Ref": 1, "Cleric": 8, LIFE: 8},
        )
        self.assertEqual(record["unit"], 10**12)
        self.assertEqual(record["checked"]["noPriest"], (572 - 132) * 4)
        self.assertEqual(record["checked"]["sample"], 68 * 9)
        self.assertEqual(
            record["checked"]["unchanged"], (572 - record["changed"]["parties"]) * 68
        )
        table = index(record, "totals")
        self.assertEqual(len(table), 108)
        for (variant, grid, location, role, wave), row in table.items():
            self.assertEqual(
                row["starts"], (572 if wave == "all" else 286) * record["unit"]
            )
            if wave == "all":
                k = variant, grid, location, role
                self.assertEqual(row, table[(*k, "1")] + table[(*k, "2")])
            self.assertEqual(row["safe"] + row["dead"] + row["open"], 4 * row["starts"])
            self.assertEqual(
                row["earned12"],
                (9 if location == "station" else 12) * row["delivered"]
                + row["protected"],
            )
            if location == "station":
                self.assertEqual(
                    row["protected"] + row["killed"] + row["militiaOpen"],
                    3 * row["starts"],
                )
            if variant != "original":
                self.assertEqual(row["heroSafe"] + row["allySafe"], row["safe"])
                self.assertEqual(row["heroDead"] + row["allyDead"], row["dead"])
                self.assertLessEqual(row["everUp"], row["atRisk"])
                self.assertLessEqual(row["anyTurn"], row["everUp"])
                self.assertLessEqual(row["recoveredTurn"], row["raised"])
                self.assertLessEqual(row["allyDown"], row["atRisk"])
            if variant == "care":
                self.assertEqual(row["sparkHero"] + row["sparkAlly"], row["spark"])
                self.assertLessEqual(row["preserveHP"], 65 * row["preserve"])
                if role != "Cleric":
                    self.assertEqual(row["sparkHero"], 0)
                if role != LIFE:
                    self.assertEqual(row["preserve"] + row["musterCast"], 0)
            else:
                self.assertFalse(row["spark"])

    def test_cross_tallies(self):
        record = read("triage")
        table = index(record, "totals")
        data = read("triage-pairs")
        self.assertEqual(data["basis"], digest(record))
        self.assertFalse(data["eligible"])
        for (arm, mode, task, role, metric), counts in index(data, "pairs").items():
            self.assertEqual(sum(counts.values()), 572 * record["unit"])
            self.assertEqual(
                counts["11"] + counts["10"], table[arm, mode, task, role, "all"][metric]
            )
            self.assertEqual(
                counts["11"] + counts["01"],
                table[arm, mode, task, "Ref", "all"][metric],
            )
        for (arm, mode, task, role), diff in index(data, "changes").items():
            a, b = ("original", "linked") if arm == "team" else ("linked", "care")
            for key in (
                "earned12",
                "delivered",
                "dead",
                "safe",
                "protected",
                "arrived",
                "acquired",
            ):
                change = (
                    table[b, mode, task, role, "all"][key]
                    - table[a, mode, task, role, "all"][key]
                )
                self.assertEqual(
                    change, diff[key + "MoreUnits"] - diff[key + "LessUnits"]
                )
        cases = read("triage-examples")
        self.assertEqual(cases["basis"], data["basis"])
        for witness in cases["witnesses"].values():
            for step in witness["after"]:
                self.assertNotIn(step[0], ["reconstruction", "gate"])
                if step[1] == "preserve":
                    self.assertEqual(step[2], witness["slot"])
                    self.assertEqual(witness["role"], LIFE)
                if step[1] in ("spark", "preserve"):
                    self.assertEqual(step[3], step[4] + 1)
                    self.assertTrue(all(0 <= q[5] <= 30 for q in step[5]))
