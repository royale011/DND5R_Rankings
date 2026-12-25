import unittest
from collections import Counter

from strength import road_overview
from strength.adventure import companion_patrol, paired_loadouts, point_measurement
from strength.adventure.captive_report import data


class PhysicalKit(unittest.TestCase):
    def test_ordinary_range_does_not_cancel_cover(self):
        class Area:
            def unhindered(self, person, weapon):
                return person == "archer" and weapon == "Longbow"

            def cover(self, a, b):
                return 0 if self.unhindered(a, b) else 2

        old = Area.unhindered, Area.cover
        g = Area()
        with companion_patrol.close_quarters(
            Area, lambda room, person, tool: person == "pistol" and tool == "Revolver"
        ):
            self.assertTrue(g.unhindered("pistol", "Revolver"))
            self.assertEqual(g.cover("pistol", "Revolver"), 2)
            self.assertTrue(g.unhindered("pistol", "Revolver"))
            self.assertFalse(g.unhindered("soldier", "Revolver"))
            self.assertEqual(g.cover("archer", "Longbow"), 0)
        self.assertFalse(g.unhindered("pistol", "Revolver"))
        self.assertEqual((Area.unhindered, Area.cover), old)

    def test_each_distinct_role_and_gear(self):
        self.assertEqual(paired_loadouts.verify(), 262)
        roles = data(paired_loadouts.PUBLIC / "pairs.csv")
        self.assertEqual(len(roles), 38)
        self.assertEqual(sum(int(x["sameCard"]) for x in roles), 21)
        self.assertEqual(sum(bool(int(x["delivered"])) for x in roles), 6)
        self.assertTrue(all(x["rankEligible"] == "False" for x in roles))
        self.assertEqual(
            sum(
                int(x["loading"])
                for x in data(paired_loadouts.PUBLIC / "observed.csv")
                if x["method"] == "same"
            ),
            8176,
        )

    def test_thirty_foot_weapon_and_loading(self):
        check = paired_loadouts.test.check_load
        self.assertEqual(check("Light Crossbow", True, False), "loading")
        self.assertEqual(check("Revolver", True, True), "recoil")
        self.assertIsNone(check("Revolver", True, False))
        self.assertIsNone(check("Revolver", False, True))

    def test_same_assignment_across_two_missions(self):
        self.assertEqual(point_measurement.verify(), 68)
        rows = data(point_measurement.PUBLIC / "situations.csv")
        self.assertTrue(all(int(x["trained"]) <= int(x["shots"]) for x in rows))
        self.assertTrue(
            all(int(x["trained"]) == 0 for x in rows if x["policy"] != "trained")
        )
        sample = road_overview.payload()
        self.assertEqual(len(sample["diagnosis"]), 131)
        self.assertEqual(
            Counter((v[0], bool(v[2])) for v in sample["diagnosis"].values()),
            {(1, False): 95, (0, True): 10, (0, False): 26},
        )
        self.assertEqual(len(sample["weapons"]), 8)
        self.assertEqual(len(sample["shots"]), 2)
        self.assertEqual(len(sample["repeats"]), 11)
        self.assertEqual(
            sample["repeats"]["Rogue/Mastermind/XGE"]["square"][8], [5, 4, 47, 54912]
        )
