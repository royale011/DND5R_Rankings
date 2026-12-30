import unittest
from fractions import Fraction as F

from strength.adventure import lily_pacing as p
from strength.adventure.captive_report import data


class Timing(unittest.TestCase):
    def test_registration(self):
        p.run()
        self.assertEqual(len(set(p.sample())), 76)
        before = {
            (q["identity"], q["variant"], q["method"], q["wave"]): q
            for q in data(p.original.PUBLIC / "results.csv.gz")
        }
        rows = data(p.PUBLIC / "steps.csv.gz")
        self.assertEqual(len(rows), 10260)
        for q in rows:
            last = before[q["identity"], q["variant"], q["choice"], q["wave"]]
            self.assertEqual(q["open"], last["open"])
            self.assertLessEqual(int(q["four"]), int(q["open"]))
            self.assertLessEqual(int(q["broken"]), int(q["saves"]))
            if q["pace"] == "repeat":
                self.assertEqual(q["retained"], "0")
                for column in ("lostNet", "equalNet", "equalKnown", "lostKnown"):
                    self.assertEqual(q[column], last[column])
            for k in ("lost", "equal"):
                self.assertEqual(
                    float(F(int(q[k + "Known"]) - int(q[k + "Ref"]), 48 * int(q["n"]))),
                    float(q[k + "Net"]),
                )

    def test_drops(self):
        first = data(p.original.PUBLIC / "changes.csv.gz")
        scope = "5/tricks/allThree/equal"
        profiles = {
            (t["identity"], t["variant"])
            for t in first
            if t["scope"] == scope and F(t["change"]) < 0
        }
        self.assertEqual(len(profiles), 63)
        rows = data(p.PUBLIC / "changes.csv.gz")
        for action in ("sustain", "cooperate"):
            matches = [
                x
                for x in rows
                if x["scope"] == f"5/tempo/equal/asRecorded/{action}/allThree/{action}"
                and (x["identity"], x["variant"]) in profiles
            ]
            self.assertEqual(len(matches), 63)
            self.assertTrue(all(F(x["change"]) >= 0 for x in matches))
            self.assertTrue(all(x["rankEligible"] == "False" for x in matches))
