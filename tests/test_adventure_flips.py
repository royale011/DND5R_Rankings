"""Integer ticket representation cannot create a credible subclass gain."""

import unittest
from collections import Counter
from fractions import Fraction as Q

from strength.adventure import flip_report as replay
from strength.adventure import mass_check as precision
from strength.adventure.captive_report import data


class Effects(unittest.TestCase):
    def test_round_trip_and_envelope(self):
        precision.boundaries([(Q(1, 3), 3), (Q(1, 3), 4), (Q(1, 3), 3)], 10)
        with self.assertRaises(ValueError):
            precision.boundaries([(Q(1, 3), 4), (Q(1, 3), 3), (Q(1, 3), 3)], 10)
        self.assertEqual(precision.uncertainty(1, 100), 0)
        self.assertEqual(precision.uncertainty(2, 10, 100), Q(3, 20))
        with self.assertRaises(ValueError):
            precision.boundaries([(1.0, 1)], 1)

    def test_all_observed_reversals(self):
        self.assertEqual(replay.verify(), 3720)
        self.assertEqual(precision.verify(), 65)
        rows = data(replay.PUBLIC / "comparison.csv")
        flips = Counter(
            t["grid"] for t in rows if t["batch"] == "all" and t["opposite"] == "1"
        )
        self.assertEqual(dict(flips), {"square": 43, "alternating": 33})
        audit = data(precision.PUBLIC / "checks.csv")
        self.assertEqual(sum(t["small"] == "4" for t in audit), 53)
        self.assertEqual(sum(t["stable"] == "1" for t in audit), 4)
        x = next(
            t
            for t in data(precision.PUBLIC / "difference.csv")
            if "Forge Adept" in t["identity"]
            and t["batch"] == "all"
            and t["grid"] == "square"
        )
        self.assertEqual((x["tickets"], x["source"], x["direction"]), ("-31", "0", "0"))
