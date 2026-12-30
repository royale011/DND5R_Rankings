"""Additional independent 4A openings under the previously frozen conditions."""

import csv
import unittest
from fractions import Fraction as F

from strength.adventure import attempt_stability as panels


class NewOpenings(unittest.TestCase):
    def test_all_controls_and_both_distance_runs(self):
        summary = panels.verify()
        self.assertFalse(summary["rankEligible"])
        self.assertEqual(summary["grid"], {"primary": "square", "quarantined": {}})
        self.assertEqual((summary["newSeeds"], summary["runs"]), (256, 2048))
        with (panels.PUBLIC / "pairs.csv").open(encoding="utf-8-sig") as f:
            cases = list(csv.DictReader(f))
        self.assertEqual(
            len({(r["grid"], r["choice"], r["seed"]) for r in cases}), 1024
        )
        seen = set()
        for panel in range(1, 5):
            seeds = {r["seed"] for r in cases if r["panel"] == str(panel)}
            self.assertEqual(len(seeds), 64)
            self.assertTrue(seen.isdisjoint(seeds))
            seen.update(seeds)
        with (panels.PUBLIC / "blocks.csv").open(encoding="utf-8-sig") as f:
            groups = list(csv.DictReader(f))
        self.assertEqual(len(groups), 20)
        for g in groups:
            pair = [
                row
                for row in cases
                if (row["grid"], row["choice"]) == (g["grid"], g["choice"])
                and (g["panel"] == "all" or row["panel"] == g["panel"])
            ]
            self.assertEqual(len(pair), int(g["n"]))
            for k in ("low", "high", "longLow", "longHigh", "lifeLow", "lifeHigh"):
                self.assertEqual(F(g[k]), sum(F(t[k]) for t in pair) / len(pair))
            self.assertLessEqual(F(g["longLow"]), F(g["low"]))
            self.assertLessEqual(F(g["high"]), F(g["longHigh"]))
        fixed = {
            g["choice"]: g
            for g in groups
            if g["panel"] == "all" and g["grid"] == "square"
        }
        self.assertEqual(
            [int(fixed[k]["clears"]) for k in ("plain", "swift")], [20, 113]
        )
