"""L28 reporting must not replace the opening denominator with touch or damage counts."""

import json
import unittest
from collections import Counter
from pathlib import Path

from strength.adventure.validation import digest

ROOT = Path(__file__).resolve().parents[1] / "docs/work-notes/life-20261230"
ROLE = "Cleric/Life Domain/XPHB"


def read(k):
    x = json.loads((ROOT / (k + ".json")).read_bytes())
    return x


def convert(rows):
    return {(grid, name, batch): Counter(data) for grid, name, batch, data in rows}


class Shaft(unittest.TestCase):
    def test_post(self):
        earlier = read("triage")
        raw = read("shaft-return")
        self.assertFalse(raw["eligible"])
        self.assertEqual(raw["source"], earlier["inputs"][2])
        by = convert(raw["rows"])
        self.assertEqual(len(by), 18)
        counts = Counter(raw["raw"])
        self.assertEqual(counts["starts"], 572 * 34)
        self.assertEqual(counts["lower"], counts["newReceipt"])
        self.assertEqual(counts["upper"], counts["upperLive"] + counts["upperDead"])
        self.assertEqual(
            counts["touch"] + counts["word"],
            sum(counts[f"slot{rank}"] for rank in range(1, 5)),
        )
        totals = {
            (grid, role, batch): Counter(data)
            for arm, grid, task, role, batch, data in earlier["totals"]
            if arm == "care" and task == "colossus"
        }
        for key, c in by.items():
            self.assertEqual(totals[key]["delivered"], c["before"])
            self.assertEqual(totals[key]["acquired"], c["obtained"])
            self.assertEqual(c["safe"], c["heroSafe"] + c["allySafe"])
            self.assertEqual(c["outsideOnly"] + c["crossed"], c["safe"])
            self.assertEqual(c["starts"] * 4, c["safe"] + c["dead"] + c["unknown"])
            self.assertEqual(c["upper"], c["upperDead"] + c["upperLive"])
            self.assertEqual(c["delivered"], c["before"] + c["newReceipt"])
        witnesses = read("shaft-visits")
        self.assertEqual(witnesses["basis"], digest(raw))
        z = witnesses["witnesses"]["touch"]
        self.assertEqual(z["index"], 146)
        self.assertEqual(z["trace"]["extra"], [["cast", 1, "Cure Wounds", 1, 1]])
        self.assertEqual(z["trace"]["actions"], [["rescue", 1, 2, "touch", 9]])
        self.assertEqual(z["trace"]["post"][8]["crossed"], 4)

    def test_retry(self):
        original = read("shaft-return")
        trial = read("shaft-retry")
        self.assertEqual(original["observed"], trial["old"])
        self.assertFalse(trial["eligible"])
        self.assertEqual(trial["selected"], 456)
        self.assertEqual(trial["scale"], 20 * original["mass"])
        self.assertEqual(trial["raw20"]["lowerDead"], 20)
        self.assertEqual(trial["raw20"]["retryConsidered"], 20 * trial["selected"])
        data = convert(trial["rows"])
        initial = convert(original["rows"])
        self.assertEqual(data.keys(), initial.keys())
        for (grid, role, batch), c in data.items():
            old = initial[grid, role, batch]
            self.assertEqual(c["starts"], 20 * old["starts"])
            self.assertEqual(c["first"], 20 * old["delivered"])
            self.assertEqual(
                c["delivered"], c["first"] + c["retryDoor"] + c["retryRescue"]
            )
            self.assertEqual(
                c["starts"],
                sum(
                    c[key]
                    for key in (
                        "delivered",
                        "beforeDead",
                        "beforeUnresolved",
                        "upperDead",
                        "upperLive",
                        "lowerDead",
                        "lowerUnresolved",
                    )
                ),
            )
            self.assertEqual(c["safe"], c["crossed"] + c["outsideOnly"])
            self.assertEqual(c["safe"] + c["dead"] + c["unknown"], 4 * c["starts"])
            self.assertEqual(c["heroSafe"] + c["allySafe"], c["safe"])
            if batch == "all":
                self.assertEqual(c, data[grid, role, "1"] + data[grid, role, "2"])
        self.assertEqual(len(trial["sensitivity"]), 12)
        for grid, batch, other, den, delta, upper, full in trial["sensitivity"]:
            a, b = data[grid, ROLE, batch], data[grid, other, batch]
            self.assertEqual(den, a["starts"])
            self.assertEqual(delta, a["delivered"] - b["delivered"])
            self.assertEqual(upper, [delta - b["upperLive"], delta + a["upperLive"]])
            self.assertEqual(
                full,
                [
                    upper[0] - b["beforeUnresolved"] - b["lowerUnresolved"],
                    upper[1] + a["beforeUnresolved"] + a["lowerUnresolved"],
                ],
            )
        q = trial["examples"]["fraction"]
        self.assertEqual((q["index"], q["credit20"]), (44, 12))
        self.assertEqual(sum(x[4] for x in q["summary"]), 12)
