import unittest
from collections import Counter
from fractions import Fraction as F

from strength import goldwarren_window
from strength.adventure import benefit_review as review
from strength.adventure.captive_report import data


class Changes(unittest.TestCase):
    def test_confirmed_and_bounded_directions(self):
        c = review.contrast((0, 1), (F(1, 4), 1), (0, 1), (F(1, 2), 1))
        self.assertEqual((c["known"], c["bounds"]), ("opposite-up", "open"))
        self.assertEqual(c["netChange"], -F(1, 4))
        bad = review.contrast((3, 3), (2, 2), (4, 4), (1, 1))
        self.assertEqual(
            (bad["known"], bad["bounds"]), ("opposite-down", "opposite-down")
        )
        with self.assertRaises(ValueError):
            review.contrast((2, 1), (0, 1), (0, 1), (0, 0))

    def test_linked_history(self):
        self.assertEqual(
            review.review(),
            {"history.csv": 1465, "opposites.csv.gz": 9890, "further.csv": 370},
        )
        historical = review.history()
        self.assertEqual(
            data(review.PUBLIC / "history.csv")[: len(historical)], historical
        )
        v = data(review.PUBLIC / "opposites.csv.gz")
        self.assertEqual(
            Counter(z["scope"].split("/")[1] for z in v),
            {"gold": 9836, "fighter": 17, "sword": 26, "casting": 10, "reentry": 1},
        )
        for z in v:
            self.assertEqual(z["rankEligible"], "False")
            self.assertLess(F(z["change"]) * F(z["netChange"]), 0)

    def test_lookup(self):
        self.assertEqual(
            goldwarren_window.PAGE.read_bytes(), goldwarren_window.render()
        )
        p = goldwarren_window.payload()
        self.assertEqual(len(p["profiles"]), 566)
        self.assertEqual(len({(row[1], row[4]) for row in p["profiles"]}), 566)
        self.assertEqual(
            [p["feet"][g]["reach"] for g in ("square", "alternating")], [30, 35]
        )
        self.assertEqual(len({r[0] for r in p["profiles"] if r[2] == "build"}), 10)
        profiles = {v[1]: v[3] for v in p["profiles"]}
        trial = p["charts"]["square"]["rubble"]["trios"]
        self.assertGreater(trial[profiles["Bard"]][2], trial[profiles["Ref"]][2])
        self.assertLess(trial[profiles["Bard"]][1], trial[profiles["Ref"]][1])
