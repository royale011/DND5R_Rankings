"""Pay each interaction, preserve the two distinct items, and keep the order of turns."""

import csv
import unittest
from copy import deepcopy

from strength.adventure import shore_cargo_report as report


class Cargo(unittest.TestCase):
    def test_held_out(self):
        meta = report.verify()
        self.assertFalse(meta["rankEligible"])
        self.assertEqual(meta["grid"], {"primary": "square", "quarantined": {}})
        self.assertEqual((meta["runs"], meta["pairs"]), (896, 768))
        with (report.PUBLIC / "summary.csv").open(encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 4)
        for r in rows:
            self.assertEqual(
                (int(r["n"]), int(r["gain"]), int(r["lost"])),
                (64, 3, 0) if r["panel"] == "new" else (320, 9, 0),
            )
            self.assertEqual(
                int(r["oldDelivery"]) + int(r["gain"]), int(r["newDelivery"])
            )

    def test_both_transfers_are_real(self):
        first = report.store.restore(report.rescue.PUBLIC)
        arms = report.store.restore(report.PUBLIC)
        for seed in (12104025, 12104038, 15634202, 89251211):
            row = next(x for x in arms["square-1"] if x["seed"] == seed)
            prior = next(
                x
                for x in first["square"]
                if x["seed"] == seed and x["shore"]["priority"] == "first"
            )
            report.exchange("square", row, prior)
            self.assertEqual(
                row["relief"]["mission"]["passengers"], ["wizard", "warlock"]
            )
            self.assertTrue(row["vane"])
            self.assertFalse(prior["vane"])
            a, b = row["exchanges"]
            self.assertEqual(a[1], "rogue")
            self.assertEqual(a[3:6], ["free", "give", "B6-gem"])
            if seed == 12104025:
                self.assertEqual(b[3:6], ["main", "give", "B13-gem"])
            else:
                self.assertEqual(b[3:6], ["free", "take", "B13-gem"])
            for field in ("early", "double", "wrong", "missing"):
                v = deepcopy(row)
                if field == "early":
                    v["exchanges"][1][0] = v["gestures"][0][1] - 6
                if field == "double":
                    v["exchanges"][1][3] = "free" if seed == 12104025 else "main"
                if field == "wrong":
                    v["exchanges"][0][5] = "B13-gem"
                if field == "missing":
                    v["exchanges"].pop()
                with self.assertRaises(ValueError):
                    report.exchange("square", v, prior)
