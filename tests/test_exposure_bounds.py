import unittest

from strength.adventure import exposure_bounds as e


class Evidence(unittest.TestCase):
    def test_harm(self):
        for t in (
            {"first": True, "second": True},
            {"first": True, "second": False},
            {"first": False, "second": False},
        ):
            self.assertEqual(e.Exposure().settle(25, 0, trials=t), {25, 0})
            for source in ("source", "actual-path", "whole-region"):
                self.assertEqual(e.Exposure(True, source).settle(25, 0, trials=t), {25})
                self.assertEqual(e.Exposure(False, source).settle(25, 0, trials=t), {0})
            self.assertEqual(e.Exposure().settle(0, 0, trials=t), {0})
        self.assertRaises(ValueError, e.Exposure, True, "example")
        self.assertRaises(ValueError, e.Exposure, True)
        self.assertRaises(ValueError, e.Exposure, None, "actual-path")
        self.assertRaises(ValueError, e.Exposure().settle, 25, 0, trials={})

    def test_matched_sites(self):
        a = {"a": True, "b": False}
        self.assertEqual(e.paired(a, a), (0, 0))
        self.assertEqual(e.paired(a, {"a": False, "b": True}), (-1, 1))
        self.assertRaises(ValueError, e.paired, a, {"b": True})

    def test_all(self):
        e.run()
        rows = e.fight.gate.jobs.data(e.PUBLIC / "bounds.csv")
        self.assertEqual(len(rows), 300)
        for t in rows:
            self.assertLessEqual(int(t["deltaLow"]), int(t["deltaHigh"]))
            self.assertEqual(
                int(t["siteHigh"]) - int(t["siteLow"]), int(t["disagreement"])
            )
            self.assertEqual(
                (t["actualPlaceKnown"], t["rankEligible"]), ("False", "False")
            )


if __name__ == "__main__":
    unittest.main()
