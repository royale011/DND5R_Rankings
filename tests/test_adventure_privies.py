import unittest
from unittest.mock import patch

from strength.adventure import gala_aisle as second
from strength.adventure import gala_aisle_report as receipt
from strength.adventure import gala_refuge as first
from strength.adventure.captive_report import data


class PublicPassage(unittest.TestCase):
    def test_public_door_only_before_closing(self):
        for grid in first.grid_policy.MODES:
            self.assertEqual(first.approach(grid, "timed", False), 24)
            self.assertEqual(first.approach(grid, "timed", True), 36)
            self.assertEqual(first.advance(7152, grid, "crowd", False), 7194)
            self.assertIsNone(first.advance(7158, grid, "crowd", False))
            self.assertIsNone(first.advance(7152, grid, "minute", False))
            path, prices = second.legs(grid)
            self.assertNotIn(first.DOOR, path)
            self.assertEqual(sum(prices), 120 if grid == "square" else 125)
        with self.assertRaises(ValueError):
            first.advance(7200, "square", "timed", False)

    def test_all_distances_change_together(self):
        check = second.checked

        def mismatch(mode, *args):
            second.grid.consistent(mode != "square", "primary")
            check(mode, *args)

        with patch.object(second, "checked", mismatch):
            self.assertEqual(receipt.paths()["primary"], "alternating")
        with (
            patch.object(
                first, "geometry", side_effect=second.grid.RangeConflict("both")
            ),
            self.assertRaises(second.grid.RangeConflict),
        ):
            receipt.paths()
        with (
            patch.object(second, "checked", side_effect=ValueError("missing evidence")),
            self.assertRaisesRegex(ValueError, "missing evidence"),
        ):
            receipt.paths()

    def test_first_success_and_limited_opportunity(self):
        with patch.object(second.museum_floor, "die", side_effect=(9, 10, 2, 10)):
            self.assertEqual(
                second.attempt(22, 1, 3), [[9, 10], [2, 10], [40, 60], "stand"]
            )
        with patch.object(second.museum_floor, "die", side_effect=(10, 10)):
            self.assertEqual(
                second.attempt(22, 1, 2), [[10], [10], [60, 40], "gallery-entry"]
            )
        with patch.object(second.museum_floor, "die", side_effect=(9, 9)):
            self.assertEqual(second.attempt(22, 1, 3)[-1], "not-hidden")
        with patch.object(second.museum_floor, "die", side_effect=(10,)):
            self.assertEqual(second.attempt(22, 1, 0)[-1], "hold")

    def test_spent_resources_and_distinct_clocks(self):
        self.assertEqual(receipt.verify(), 256)
        a = data(receipt.PUBLIC / "clocks.csv")
        rows = {
            v["early"]: v
            for v in a
            if v["grid"] == "square"
            and v["watch"] == "close"
            and v["source"] == "no return"
            and v["plan"] == "crowd"
            and v["exchange"] == "1"
        }
        self.assertEqual(
            (rows["0"]["stall"], rows["1"]["stall"], rows["1"]["pending"]),
            ("0", "80", "32"),
        )
        teams = [v for v in data(receipt.PUBLIC / "approach.csv") if v["arm"] == "all"]
        for v in teams:
            self.assertEqual(v["n"], "3584")
            self.assertEqual(v["contact"], "2464")
            self.assertEqual(v["free"], "1048")
            self.assertEqual(v["handed"], "1812" if v["grid"] == "square" else "1720")
            self.assertEqual(v["rankEligible"], "False")
        for v in data(receipt.PUBLIC / "comparisons.csv"):
            if v["arm"] != "ward":
                self.assertEqual(v["affectedSeeds"], "0")
