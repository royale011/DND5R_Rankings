import csv
import unittest
from fractions import Fraction as F
from itertools import product

from strength.adventure import cove_detection as view


class Detection(unittest.TestCase):
    def test_control_cohort_and_senses(self):
        meta = view.verify()
        self.assertFalse(meta["rankEligible"])
        self.assertEqual(meta["passive"], {"B1": 13, "B2": 15, "B4": 12, "B6": 16})
        with (view.PUBLIC / "faces.csv").open(encoding="utf-8-sig") as stream:
            rows = list(csv.DictReader(stream))
        for mode in view.grid.MODES:
            cases = [r for r in rows if r["grid"] == mode]
            self.assertEqual(len(cases), 20)
            self.assertEqual(sum(int(v["selected"]) for v in cases), 1024)
            self.assertEqual(
                [int(v["total"]) for v in cases if int(v["selected"])],
                list(range(17, 28)),
            )

    def test_safe_second_attempt_and_first_known_success(self):
        events = [a if a >= 8 else b for a, b in product(range(1, 21), repeat=2)]
        self.assertEqual(
            {d: F(events.count(d), 400) for d in range(8, 21)}, view.distribution(2)
        )
        self.assertEqual(
            sum(v for d, v in view.distribution(2).items() if d + 7 > 16), F(297, 400)
        )
        self.assertEqual(
            sum(v for d, v in view.distribution(1).items() if d + 7 > 16), F(11, 20)
        )

    def test_perception_must_have_a_channel(self):
        self.assertEqual(view.chance(16), 1)
        self.assertEqual(view.chance(16, [15]), 1)
        self.assertEqual(view.chance(16, [16]), 0)
        self.assertEqual(view.chance(27, observed=True), 0)
        with self.assertRaises(ValueError):
            view.chance(14)

    def test_one_search_after_a_cue_not_every_footstep(self):
        odds = (
            sum(view.chance(d + 7, [13, 15, 16], search=6) for d in range(8, 21)) / 20
        )
        self.assertEqual(odds, F(33, 80))
        self.assertEqual(view.chance(17, [16]), view.chance(17, [16] * 120))

    def test_scenarios_are_alternatives_not_independent_rooms(self):
        with (view.PUBLIC / "conditions.csv").open(encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 48)
        for row in rows:
            self.assertEqual(
                sum(F(row[s]) for s in ("noHide", "detected", "stillHidden")), 1
            )
