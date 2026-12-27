import unittest
from collections import Counter, defaultdict
from fractions import Fraction as F

from strength.adventure import lily_aim_report as report
from strength.adventure import lily_fuel
from strength.adventure.captive_report import data


class DirectSpells(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        lily_fuel.verify()

    def test_area_limits(self):
        facts = data(report.PUBLIC / "cards.csv.gz")
        for t in facts:
            self.assertEqual(t["rankEligible"], "False")
            if t["policy"] == "protect":
                self.assertEqual(t["zone"], "0")
            if t["policy"] in ("one", "stove"):
                self.assertEqual(t["wide"], "0")
            if t["policy"] in ("stove", "edge", "oneDie", "twoDice"):
                self.assertEqual(t["zone"], t["shatter"])
            self.assertLessEqual(int(t["arrived"]), int(t["fuel"]))
            if t["card"] != report.CARD:
                self.assertEqual(t["selfBoosts"], "0")
            self.assertEqual(int(t["zone"]) + int(t["splash"]), int(t["focus"]))

    def test_both_teams(self):
        rows = data(report.PUBLIC / "results.csv.gz")
        ref = {
            (t["mode"], t["batch"], t["policy"]): F(t["own"])
            for t in rows
            if t["i"] == "337"
        }
        by = defaultdict(set)
        for t in rows:
            self.assertEqual(t["rankEligible"], "False")
            self.assertEqual(
                F(t["own"]) - F(t["net"]), ref[t["mode"], t["batch"], t["policy"]]
            )
            by[t["i"], t["mode"], t["batch"]].add((t["entered"], t["tries"]))
        self.assertTrue(all(len(r) == 1 for r in by.values()))

    def test_intersection(self):
        rows = data(report.PUBLIC / "vertices.csv")
        self.assertEqual(
            Counter(t["mode"] for t in rows), {"square": 64, "alternating": 64}
        )
        for m in ["square", "alternating"]:

            def points(stem, r, person="[23, 7]", inset="0", m=m):
                (q,) = [
                    t
                    for t in rows
                    if t["mode"] == m
                    and t["scene"] == stem
                    and t["radius"] == str(r)
                    and t["victim"] == person
                    and t["inset"] == inset
                ]
                return int(q["most"])

            self.assertEqual(points("approach", 10), 1)
            self.assertEqual(points("across", 10), 0)
            self.assertEqual(points("both", 10), 2)
            self.assertEqual(points("far", 20), 0)
            self.assertEqual(points("far", 20, "[24, 7]"), 1)

    def test_same_battle(self):
        costs = data(lily_fuel.PUBLIC / "costs.csv")
        for r in costs:
            self.assertEqual(int(r["fightOnly"]) + int(r["feeOnly"]), int(r["total"]))
            if r["arm"] == "edge":
                self.assertEqual(int(r["fuel"]) + int(r["feeChanged"]), 0)
            self.assertLessEqual(int(r["paid"]), int(r["fuel"]))
            self.assertEqual(r["rankEligible"], "False")
        differences = data(lily_fuel.PUBLIC / "differences.csv")
        self.assertTrue(any(t["base"] == t["paid"] != t["unpaid"] for t in differences))
        self.assertTrue(any(t["base"] != t["paid"] == t["unpaid"] for t in differences))
        self.assertTrue(all(t["rankEligible"] == "False" for t in differences))
