import unittest
from collections import Counter
from fractions import Fraction as F

from strength.adventure import hearing_register
from strength.adventure import upper_overlap as u
from strength.adventure.captive_report import data


class UpperRange(unittest.TestCase):
    def test_only_identical_evidence_cancels_in_the_matching_case(self):
        a = Counter({(100, 0, "a"): 1, (100, 1, "b"): 1, (102, 0, "c"): 1})
        b = Counter({(100, 0, "a"): 1, (100, 1, "other"): 1, (102, 1, "c"): 1})
        self.assertEqual(
            [u.changes(a, b, k) for k in u.RULES],
            [(-3, 3), (-2, 2), (-1, 1), (0, 0), (0, 0)],
        )
        self.assertEqual(u.changes(a, Counter(), "separate"), (0, 3))
        self.assertRaises(ValueError, u.changes, a, b, "global-percentage-guess")
        self.assertEqual(u.locate(F(0), F(1, 100)), "open")

    def test_rebuild_from_signed_endpoints(self):
        self.assertEqual(u.process(), {"exposure": 144, "pairs": 1800, "summary": 120})
        all_ = data(u.PUBLIC / "summary.csv")
        natural = [
            v
            for v in all_
            if (v["origin"], v["grid"], v["exit"], v["batch"])
            == ("original", "square", "same", "all")
        ]
        self.assertEqual([v["link"] for v in natural], list(u.RULES))
        self.assertEqual([int(v["open"]) for v in natural], [15, 13, 3, 3, 2])
        q = u.factor()
        for r in data(u.PUBLIC / "exposure.csv"):
            self.assertEqual(F(r["known"]), F(r["confirmedPair"]) * q)
            self.assertEqual(F(r["width"]), F(r["high"]) - F(r["low"]))
            self.assertEqual(r["rankEligible"], "False")
        for r in data(u.PUBLIC / "pairs.csv.gz"):
            self.assertEqual(r["status"], u.locate(F(r["low"]), F(r["high"])))
            self.assertLessEqual(F(r["low"]), F(r["base"]))
            self.assertLessEqual(F(r["base"]), F(r["high"]))

    def test_table_scopes(self):
        self.assertEqual(
            hearing_register.verify(), {"wording": 8, "history": 1650, "checks": 5925}
        )
        new = data(hearing_register.PUBLIC / "history.csv")
        self.assertEqual([int(row["n"]) for row in new[1465:]], [565] * 185)
        self.assertEqual(
            sum(
                int(row["opposite-up"]) + int(row["opposite-down"])
                for row in new[1465:]
            ),
            44358,
        )
