import unittest
from collections import Counter

from strength import road_overview
from strength.adventure import companion_patrol as patrol
from strength.adventure import companion_report as cards
from strength.adventure import readiness_panel, spellshot_review
from strength.adventure.captive_report import data


class Roster(unittest.TestCase):
    def test_manifest(self):
        self.assertEqual(cards.verify(), 446)
        self.assertEqual(spellshot_review.verify(), 48)
        self.assertEqual(readiness_panel.verify(), 548)
        rows = data(readiness_panel.PUBLIC / "readiness.csv")
        self.assertEqual(
            Counter(t["role"] for t in rows),
            {"base": 28, "subclass": 509, "replacement": 1, "build": 10},
        )
        self.assertTrue(all(z["rankEligible"] == "False" for z in rows))
        self.assertEqual(sum(z["sameRecord"] == "1" for z in rows), 131)
        self.assertEqual(
            {z["variant"] for z in rows if z["role"] == "build"},
            {"default", "Fighter2_turret"},
        )

    def test_distinct_types(self):
        rows = data(cards.PUBLIC / "gear.csv")
        for t in rows:
            if t["body"] == "Wolf":
                self.assertEqual(
                    (t["far"], t["stock"], t["near"], t["carried"]),
                    ("none", "0", "Bite", "0"),
                )
            if t["body"] == "Guard":
                self.assertIn(t["far"], ("Javelin", "Spear"))
            if t["body"] == "Priest Acolyte":
                self.assertEqual((t["far"], t["stock"]), ("Radiant Flame", "0"))
            if t["body"] == "Gunslinger":
                self.assertEqual(
                    t["far"], "Revolver" if t["arm"] == "ordinary" else "Musket"
                )
                self.assertEqual(t["stock"], "50")
        self.assertEqual(len(rows), 48)

    def test_first_actual_collapse_only(self):
        self.assertTrue(patrol.eligible(2, 2, 107, False))
        for hp, injury, spent in ((2, 1, 0), (0, 15, 0), (2, 2, 1), (2, 109, 0)):
            self.assertFalse(patrol.eligible(hp, injury, 107, spent))

    def test_no_restock_or_borrowed_slots(self):
        one = next(
            v
            for v in data(cards.PUBLIC / "continuations.csv")
            if v["policy"] == "guided" and v["grid"] == "square" and v["batch"] == "all"
        )
        self.assertEqual(
            [
                int(one[k])
                for k in (
                    "arrived",
                    "allPresent",
                    "both",
                    "leftHere",
                    "leftPrior",
                    "added",
                    "lost",
                )
            ],
            [82, 75, 62, 516, 319, 1, 1],
        )
        with self.assertRaises(ValueError):
            spellshot_review.payments(
                [10, 11, 1, [1, 1, 1, 0]],
                [1, 1, 1, 0],
                [1, 1, 0, 0],
                [["Counterspell", 2]],
            )
        rows = [
            v
            for v in data(spellshot_review.PUBLIC / "slots.csv")
            if v["batch"] == "all" and v["grid"] == "square" and v["repeat"] == "8"
        ]
        self.assertEqual(
            {
                (v["policy"], int(v["common"]), int(v["counter"]), int(v["finish"]))
                for v in rows
            },
            {("original", 496, 23, 5), ("guided", 496, 119, 1)},
        )

    def test_view(self):
        self.assertEqual(road_overview.PAGE.read_bytes(), road_overview.render())
        profiles = road_overview.payload()["roles"]
        self.assertEqual(len(profiles), 548)
        self.assertEqual(Counter(p[2] for p in profiles)["cancel"], 2)
        self.assertIn("兽心道途", {p[0] for p in profiles})
