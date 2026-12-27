import unittest
from collections import defaultdict
from fractions import Fraction as F

from strength.adventure import lily_backup_report as report
from strength.adventure.captive_report import data


class FollowUp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        report.verify()
        cls.rows = data(report.PUBLIC / "results.csv.gz")

    def test_only_verified_help(self):
        for r in data(report.PUBLIC / "cards.csv.gz"):
            self.assertEqual(r["rankEligible"], "False")
            self.assertEqual(
                int(r["rescue"]),
                sum(
                    int(r[k])
                    for k in ("word", "wounds", "lay", "spark", "monkFocus", "light")
                ),
            )
            if r["plan"] in ("last", "stop", "oneRisk", "once"):
                self.assertEqual(r["rescue"], r["groups"])
            if r["plan"] in ("capacity", "care", "later"):
                self.assertEqual(r["rescue"], "0")
            if r["plan"] in ("watch1", "press1"):
                self.assertEqual(r["lay"], r["emergency"])
            self.assertEqual(r["minLay"] == "", r["design"] == "opening")
            self.assertEqual(int(r["focus"]), int(r["zone"]) + int(r["splash"]))

    def test_paired_totals(self):
        controls = {
            (r["design"], r["plan"], r["mode"], r["batch"]): F(r["own"])
            for r in self.rows
            if r["i"] == "337"
        }
        equal = defaultdict(set)
        for r in self.rows:
            self.assertEqual(
                F(r["own"]) - F(r["net"]),
                controls[r["design"], r["plan"], r["mode"], r["batch"]],
            )
            equal[r["design"], r["mode"], r["batch"], r["i"]].add(
                (r["dead"], r["down"], r["entered"], r["slots"])
            )
        self.assertTrue(all(len(v) == 1 for v in equal.values()))
