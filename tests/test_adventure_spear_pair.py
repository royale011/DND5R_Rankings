import unittest

from strength import road_overview
from strength.adventure import ability_witness, spear_pair, spear_results
from strength.adventure.captive_report import data


class SpearChecks(unittest.TestCase):
    def test_growth_and_account(self):
        self.assertEqual(spear_pair.scores(), (5, 0, 4, -1, 3, -1))
        p = spear_pair.purchase()
        self.assertEqual((p["budget"], p["cost"], p["weight"]), (545500, 153700, 15100))
        self.assertEqual(p["items"]["Spear"], 8)
        self.assertGreater(p["budget"], p["cost"])

    def test_no_free_refill(self):
        left = spear_results.armory({"initial": 8, "shots": 6}, "trail", 8, False)
        self.assertEqual(left, 2)
        with self.assertRaises(ValueError):
            spear_results.armory({"initial": 8}, "station", left, True)
        with self.assertRaises(ValueError):
            spear_results.armory({"initial": 2, "shots": 3}, "station", left, True)
        with self.assertRaises(ValueError):
            spear_results.armory(
                {"initial": 2, "hits": 3, "proficiency": 1}, "trail", 2, False
            )
        with self.assertRaises(ValueError):
            spear_results.armory(
                {"initial": 2, "hits": 1, "proficiency": 1, "onThrow": 1},
                "trail",
                2,
                True,
            )

    def test_previously_selected_events_are_diagnostic(self):
        notes = ability_witness.selection()
        self.assertEqual(len(notes), 13)
        self.assertEqual(notes[15], "muscle")
        self.assertEqual(notes[6], "neko")

    def test_strength_under_both_rulers(self):
        self.assertEqual(spear_results.verify(), 87)
        t = road_overview.payload()["blades"]
        self.assertEqual(t["square"]["road"]["Base"], [712, 185, 29])
        self.assertEqual(t["square"]["road"]["Active"], [754, 202, 41])
        self.assertEqual(t["square"]["road"]["safeNet"], -83)
        self.assertEqual(t["alternating"]["road"]["safeNet"], 100)
        for g in t:
            for k in ("road", "same", "fast"):
                self.assertGreater(t[g][k]["change"], 0)
        items = data(spear_results.PUBLIC / "costs.csv")
        self.assertEqual(
            sum(int(t["contacts"]) for t in items if t["site"] == "station"), 6440
        )
        routes = data(spear_results.PUBLIC / "paths.csv")
        for g in ("square", "alternating"):
            groups = [k for k in routes if k["grid"] == g and k["group"] == "paired"]
            self.assertEqual(sum(int(k["starts"]) for k in groups), 572)
            self.assertEqual(
                next(k["starts"] for k in groups if k["before"] == "changed"), "187"
            )
