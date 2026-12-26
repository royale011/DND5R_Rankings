import unittest
from fractions import Fraction as F

from strength.adventure import lily_teamwork as t
from strength.adventure.captive_report import data


class Partners(unittest.TestCase):
    def test_account(self):
        t.verify()
        self.assertEqual(len(t.selection()), 113)
        old = data(t.earlier.PUBLIC / "steps.csv.gz")
        new = data(t.PUBLIC / "timing.csv.gz")
        for x, y in zip(old, new, strict=True):
            self.assertEqual(y["rankEligible"], "False")
            for k in ("identity", "variant", "choice", "pace", "wave", "n", "open"):
                self.assertEqual(x[k], y[k])
            if x["pace"] == "repeat":
                self.assertEqual(x, y)
            self.assertLessEqual(int(y["broken"]), int(y["saves"]))
            self.assertEqual(
                float(y["equalNet"]),
                float(F(int(y["equalKnown"]) - int(y["equalRef"]), 48 * int(y["n"]))),
            )

    def test_read_all_levels(self):
        q = data(t.PUBLIC / "inventory.csv")
        self.assertEqual(len({(r["cls"], r["level"], r["group"]) for r in q}), 180)
        for row in q:
            self.assertEqual(
                int(row["listed"]) + int(row["toCheck"]), int(row["profiles"])
            )
            self.assertEqual(row["rankEligible"], "False")
        self.assertEqual(sum(int(a["toCheck"]) for a in q if a["group"] == "base"), 389)

    def test_preserve_combat_actions(self):
        survey = data(t.earlier.original.PUBLIC / "choices.csv")
        for q in survey:
            if not int(q["add"]):
                continue
            if q["identity"] == "Druid/Circle of the Moon/XPHB":
                self.assertNotIn("Starry Wisp", q["menu"])
                self.assertIn(
                    "Starry Wisp", t.earlier.original.choices.CARRIED[q["identity"]]
                )
            else:
                self.assertIn(q["combat"], q["menu"].split(" / "))
            self.assertIn("Guidance", q["menu"].split(" / "))
