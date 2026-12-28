"""Payment, impact and evacuation are separate observations."""

import csv
import io
import json
import lzma
import unittest
from pathlib import Path

from strength.adventure import workshop_precision as w
from strength.adventure import workshop_precision_audit as audit


class WestPillar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = (
            Path(__file__).resolve().parents[1] / "docs/work-notes/workshop-20261229"
        )
        cls.results = json.loads(
            lzma.decompress((cls.folder / "rolls.json.xz").read_bytes())
        )

    def test_source_and_assignment(self):
        self.assertEqual(self.results["rule"], w.PIN)
        self.assertFalse(self.results["rankEligible"])
        self.assertEqual(len(self.results["groups"]), 8)
        self.assertEqual(audit.readout("Y?Y"), [575, 1000])
        self.assertEqual(audit.readout("-?-"), [0, 425])
        with self.assertRaises(ValueError):
            audit.readout("Y--?")

    def test_full_grid_and_matching(self):
        rows = []
        for group in self.results["groups"]:
            members = group["records"]
            rows.extend(
                audit.summarize(members, group["gate"], group["style"], group["shop"])
            )
            by = {(r["grid"], r["seed"], r["label"], r["mode"]): r for r in members}
            self.assertEqual(len(members), len(by))
            for (grid, s, who, mode), v in by.items():
                base = by[grid, s, who, "base"]
                self.assertEqual(v["prior"], base["prior"])
                self.assertEqual(v["input"], base["input"])
                self.assertEqual(v["points"], audit.readout(v["masks"]["observed"]))
                if mode == "base":
                    continue
                self.assertEqual(v["paid"] + v["remaining"], w.ARMS[mode][1])
                self.assertLessEqual(v["damageConversions"], v["converted"])
                self.assertLessEqual(v["converted"], v["free"] + v["paid"])
                if mode == "empty":
                    self.assertEqual(v["ending"], by[grid, s, who, "free"]["ending"])
                if mode == "inactive":
                    self.assertEqual(v["ending"], base["ending"])
                free = set()
                seen = set()
                for turn, i, n, die, add, remaining, damage, prev, hp in v["attacks"]:
                    self.assertNotIn((turn, i), seen)
                    seen.add((turn, i))
                    if n == 1 or n + 11 >= 17:
                        self.assertEqual(die, 0)
                    self.assertTrue(0 <= add <= die)
                    if die == 8:
                        self.assertNotIn(turn, free)
                        free.add(turn)
                    self.assertEqual(
                        hp, max(0, prev - damage) if damage >= 10 else prev
                    )
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        self.assertEqual(len(rows), 96)
        self.assertEqual(
            buf.getvalue().encode("utf-8-sig"),
            (self.folder / "results.csv").read_bytes(),
        )

    def test_gains_are_not_complete_deliveries(self):
        with (self.folder / "results.csv").open(encoding="utf-8-sig") as f:
            table = [
                r
                for r in csv.DictReader(f)
                if r["grid"] == "square"
                and r["plan"] == "now"
                and r["style"] == "physical"
                and r["gear"] == "issued"
                and r["role"] == "Fighter"
            ]
        v = {r["mode"]: r for r in table}
        self.assertEqual(
            [int(v[k]["broken"]) for k in ("base", "empty", "reserve")], [9, 16, 19]
        )
        self.assertEqual([int(v[k]["paid"]) for k in ("reserve", "paid")], [77, 217])
        self.assertEqual(
            [int(v[k]["damageConversions"]) for k in ("reserve", "paid")], [58, 58]
        )
        self.assertEqual([int(v[k]["exit"]) for k in ("reserve", "paid")], [30, 30])
