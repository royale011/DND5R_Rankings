import unittest

from strength.adventure import tracked_report as tracked
from strength.adventure.captive_report import data


class FollowThrough(unittest.TestCase):
    def test_paired_receipts(self):
        self.assertEqual(tracked.verify(), 145)

    def test_unexercised_and_exercised_are_distinct(self):
        series = [
            z
            for z in data(tracked.PUBLIC / "effort.csv")
            if z["batch"] == "all" and z["grid"] == "square"
        ]
        for name in ("bear", "ward"):
            v = next(x for x in series if x["arm"] == name)
            self.assertGreater(int(v["awake"]), 0)
            self.assertEqual((v["opportunity"], v["changed"]), ("0", "0"))
        wolf = next(x for x in series if x["arm"] == "wolf")
        self.assertEqual((wolf["plus"], wolf["minus"]), ("40", "13"))
        burst = next(x for x in series if x["arm"] == "burst")
        self.assertEqual(
            (burst["burst"], burst["paid"], burst["changed"]), ("34", "68", "9")
        )

    def test_different_openings_not_a_trade(self):
        runs = [
            r
            for r in data(tracked.PUBLIC / "cases.csv")
            if r["policy"] == "burst" and r["grid"] == "square"
        ]
        self.assertEqual(
            {(r["people"], r["orig"]) for r in runs}, {("-3", "0"), ("0", "1")}
        )
        self.assertEqual(len({r["seed"] for r in runs}), 2)
        repeats = {
            r["repeat"]: r
            for r in data(tracked.PUBLIC / "stability.csv")
            if r["arm"] == "burst" and r["grid"] == "square" and r["batch"] == "all"
        }
        self.assertEqual(
            [int(repeats[str(k)]["change12"]) for k in (1, 2, 4, 8)], [6, 3, -3, -15]
        )
        self.assertTrue(all(int(r["n"]) == 572 for r in repeats.values()))
