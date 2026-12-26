import unittest
from collections import Counter

from strength.adventure import arsenal_cards as cards
from strength.adventure import arsenal_report as report
from strength.adventure import resolution_check as survey
from strength.adventure.captive_report import data


class Equipment(unittest.TestCase):
    def test_entire_group(self):
        self.assertEqual(report.verify(), 450)
        self.assertEqual(survey.verify(), 526)
        values = data(survey.PUBLIC / "parents.csv")
        self.assertEqual(
            [
                sum(int(r[k]) for r in values)
                for k in ("n", "total", "paired", "samePeople", "sameRecord")
            ],
            [502, 135, 133, 133, 126],
        )

    def test_armor_or_two_hands(self):
        self.assertEqual(cards.setup("Warlord", "Noble", 5, 4, False)[1], 18)
        self.assertEqual(cards.setup("Warlord", "Dancer", 5, 4, False), ("", 19))
        self.assertEqual(cards.setup("Tamer", "", 3, 5, True)[1], 18)
        self.assertEqual(cards.setup("Tamer", "", 3, 5, False)[1], 16)
        with self.assertRaises(ValueError):
            cards.setup("Warlord", "Noble", 5, 4, True)
        for gear in data(report.PUBLIC / "gear.csv"):
            if gear["shield"] == "1":
                self.assertEqual(gear["far"], "Dagger")
            self.assertLessEqual(int(gear["load"]), int(gear["capacity"]))

    def test_loading_limits_only_the_same_action(self):
        self.assertFalse(report.run.first.allowed("Light Crossbow", 3, {3}))
        self.assertTrue(report.run.first.allowed("Light Crossbow", 4, {3}))
        self.assertTrue(report.run.first.allowed("Shortbow", 3, {3}))

    def test_order_is_not_an_attack(self):
        vacated = {
            "at": 4,
            "recipient": 2,
            "pos": 6,
            "line": 15,
            "id": 1,
            "priority": 9,
            "end": "expired",
        }
        self.assertEqual(
            report.check_order([vacated], 0, Counter(loaded=1))["actual"], 0
        )
        successful = vacated | {
            "end": "made",
            "turn": 5,
            "instrument": "Shortbow",
            "spent": 1,
            "dist": 15,
            "limit": 320,
            "damage": 4,
        }
        self.assertEqual(
            report.check_order([successful], 0, Counter(loaded=1))["late"], 1
        )
        for change in ({"id": 0}, {"turn": 4}, {"spent": 0}, {"dist": 325}):
            with self.assertRaises(ValueError):
                report.check_order([successful | change], 0, Counter(loaded=1))
        with self.assertRaises(ValueError):
            report.check_order([vacated, vacated], 0, Counter(loaded=2))

    def test_alternate_kits_are_not_extra_roles(self):
        x = [
            t
            for t in data(report.PUBLIC / "parties.csv")
            if t["grid"] == "square" and t["batch"] == "all"
        ]
        self.assertEqual(
            [sum(z["arm"] == k for z in x) for k in report.TECHNIQUES], [33, 33, 9]
        )
        self.assertTrue(all(int(z["n"]) == 572 for z in x))
        self.assertEqual(sum(int(z["actual"]) for z in x), 1937)
