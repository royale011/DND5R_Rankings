import unittest
from fractions import Fraction as F

from strength.adventure.captive_report import data

from strength.adventure import lily_woodwork as wood


class Approaches(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        wood.verify()
        cls.rows = {
            (t["style"], t["mode"], t["entry"], int(t["batch"]), t["plan"]): t
            for t in data(wood.PUBLIC / "doors.csv.gz")
        }

    def test_windows(self):
        self.assertEqual(len(self.rows), 588)
        for (i, m, e, w, k), r in self.rows.items():
            base = self.rows[i, m, e, w, "checks"]
            self.assertEqual(r["rankEligible"], "False")
            self.assertEqual(r["waited"], base["waited"])
            self.assertEqual(r["conversation"], base["conversation"])
            self.assertLessEqual(int(r["hacking"]), int(r["diversion"]))
            self.assertEqual(
                int(r["critical"]) <= int(r["hits"]) <= int(r["blows"]), True
            )
            if k in ("trained", "narrow", "wood", "switch") and e == "team":
                self.assertEqual(r["equal"], base["equal"])
                self.assertEqual(r["hacking"], "0")
            if i == "middle":
                self.assertLessEqual(int(r["waited"]), int(r["n"]))
            if not w:
                for field in (
                    "entered",
                    "dead",
                    "blows",
                    "cost",
                    "freed",
                    "equal",
                    "substituted",
                    "waited",
                ):
                    self.assertEqual(
                        int(r[field]),
                        sum(int(self.rows[i, m, e, b, k][field]) for b in (1, 2)),
                    )

    def test_both_parties_choose(self):
        for (i, m, e, w, k), r in self.rows.items():
            ref = self.rows["ref", m, e, w, k]
            self.assertEqual(
                F(r["equalNet"]),
                F(int(r["equal"]) - int(ref["equal"]), 48 * int(r["n"])),
            )
            self.assertLessEqual(F(r["withoutNewOwnReceipts"]), F(r["equalNet"]))
            self.assertGreaterEqual(F(r["withoutNewRefReceipts"]), F(r["equalNet"]))
        self.assertGreater(
            int(self.rows["ref", "square", "team3", 0, "trained"]["ownSwings"]), 0
        )

    def test_training(self):
        arms, _ = wood.trial.armory()
        self.assertEqual((arms["Ref"]["sides"], arms["Ref"]["count"]), (8, 1))
        self.assertEqual(arms["Paladin"]["sides"], 8)
        self.assertEqual(arms["Monk"]["ability"], 1)
        self.assertEqual(arms["Barbarian"]["count"], 2)
