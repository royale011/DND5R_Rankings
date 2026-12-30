from fractions import Fraction as F
from unittest import TestCase

from strength.adventure import foundry_release as story
from strength.adventure.captive_report import data


class Calmed(TestCase):
    def test_distinct_starts(self):
        kind = story.duel.Calmed
        self.assertRaises(ValueError, kind, 60, 1, False, True, True)
        self.assertRaises(ValueError, kind, 36, 1, True, True, True)
        open_ = kind(36, 2, False, True, True)
        self.assertRaises(
            ValueError, story.duel.run, 1, "square", 1, "normal", {}, calmed=open_
        )
        self.assertRaises(
            ValueError, story.duel.run, 1, "square", 78, "reserve", {}, calmed=open_
        )
        self.assertRaises(ValueError, story.play, "Ref", 1, "square", open_, {}, {})

    def test_expected(self):
        for role, plan, rate in (
            ("Ref", "show", F(279, 400)),
            ("Fighter", "show", F(639, 800)),
            ("Fighter", "saveWind", F(279, 400)),
            ("Fighter", "pocket", F(23, 40)),
        ):
            _, immediate, added = story.speech(role, plan)
            self.assertEqual(immediate + added, rate)
        self.assertEqual(story.approach("Fighter", "saveWind", 12)[0], "Rogue")
        self.assertEqual(story.approach("Fighter", "show", 12)[0], "Fighter")

    def test_whole_denominator(self):
        story.build()
        table = data(story.PUBLIC / "results.csv")
        self.assertEqual(len(table), 48)
        for t in table:
            n = int(t["n"])
            self.assertEqual(
                F(t["confirmed"]) + F(t["withoutWindow"]) + F(t["combatOpen"]), n
            )
            self.assertEqual(int(t["delivered"]) + int(t["open"]), n)
            self.assertLessEqual(int(t["reported"]), int(t["won"]))
            if t["who"] == "Ref":
                self.assertEqual(t["wind"], t["surge"])
                self.assertEqual(t["healed"], "0")
                self.assertEqual(t["expectedWind"], "0")
        gaps = {
            (t["case"], t["batch"], t["mode"]): t
            for t in data(story.PUBLIC / "margins.csv")
        }
        for batch in "012":
            for m in story.grid.MODES:
                p = gaps["pocket", batch, m]
                q = gaps["show", batch, m]
                self.assertGreater(F(p["speech"]), F(q["speech"]))
                self.assertLess(F(p["confirmed"]), F(q["confirmed"]))
                self.assertTrue(F(q["low"]) < 0 < F(q["high"]))
