import unittest

from strength import volunteer_choices as display
from strength.adventure import rescue_goals as a
from strength.adventure import road_safety as later
from strength.adventure.captive_report import data


class Scope(unittest.TestCase):
    def test_release_without_return(self):
        self.assertIsNone(a.delivery("first", 10, None, False, True))
        self.assertFalse(a.delivery("first", 10, None, False, False))
        self.assertTrue(a.delivery("first", 10, 7200, True, False))
        for args in (
            (None, 8, True, False),
            (10, 9, True, False),
            (10, None, True, True),
            (10, 11, False, False),
        ):
            with self.assertRaises(ValueError):
                a.delivery("first", *args)

    def test_wagon_and_fire(self):
        self.assertEqual(a.verify(), 15)
        road = data(a.PUBLIC / "village.csv")
        self.assertEqual(len(road), 104)
        self.assertEqual(
            [
                sum(int(x[k]) for x in road)
                for k in ("n", "delivered", "unresolved", "failed")
            ],
            [26624, 6559, 18609, 1456],
        )
        people = data(a.PUBLIC / "fire.csv")
        self.assertEqual(
            [
                sum(int(x[k]) for x in people)
                for k in ("n", "saved0", "saved1", "saved2", "saved3")
            ],
            [6000, 1776, 0, 0, 4224],
        )

    def test_masks(self):
        source = display.payload()["stages"]
        for row in data(later.PUBLIC / "people.csv"):
            method = "standing" if row["arm"] == "stand" else "rescue"
            k = "/".join([method, row["index"], row["grid"], row["batch"]])
            v = source[k]
            self.assertEqual(
                v["first"], v["passengers"] + v["heldTheRoad"] + v["withoutTravel"]
            )
            self.assertLessEqual(v["stableSafe"], v["first"])
            self.assertLessEqual(v["stableInDanger"], v["unresolved"])
