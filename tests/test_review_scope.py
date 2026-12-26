import unittest
from fractions import Fraction as F

from strength.adventure import review_scope as live
from strength.adventure.response_value import weights as archive


class Scope(unittest.TestCase):
    def test_one_shipment(self):
        self.assertEqual(live.weights("1A", 1), {"cargo": F(3, 4), "guide": F(1, 4)})
        self.assertEqual(archive("1A", 1)["cargo/1"], F(3, 8))
        self.assertEqual(
            live.confirmed_bounds("1A", 1, {"cargo": True, "guide": None}),
            (F(3, 4), F(1)),
        )
        self.assertRaises(
            ValueError,
            live.confirmed_bounds,
            "1A",
            1,
            {"cargo/1": True, "cargo/2": True, "guide": None},
        )
        self.assertRaises(
            ValueError, live.confirmed_bounds, "1A", 1, {"cargo": 1, "guide": None}
        )
        self.assertRaises(ValueError, live.weights, "4E", 16)
        self.assertEqual(live.weights("4E", 20), {"banishment": F(1)})

    def test_roles_and_candidates(self):
        self.assertEqual(
            live.publish(), {"bank": 53, "objectives": 55, "receipts": 52, "paired": 28}
        )
        targets, plan = live.schedules()
        self.assertEqual(sum(row["total"] for row in plan), 29479)
        self.assertEqual(sum(int(row["kind"] == "candidate") for row in plan), 25)
        self.assertEqual(
            {row["key"] for row in plan if row["level"] == 13}, {"colossus", "pyarados"}
        )
        self.assertFalse(any(row["rankEligible"] for row in plan))
        self.assertEqual(sum(row["thisStudy"] for row in plan), 80)
        self.assertEqual({q["day"] for q in targets if q["separate"]}, {"1E", "4D", "4E.18"})
