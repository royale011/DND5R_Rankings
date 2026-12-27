from fractions import Fraction as F
from unittest import TestCase

from strength.adventure import foundry_answer as story
from strength.adventure.captive_report import data


class Appeals(TestCase):
    def test_no_free_retry(self):
        a = story.Appeal(False).reply(6, False)
        for t in (None, 0, 6, 20):
            self.assertFalse(a.can(18, obtained=t, display=True))
        self.assertFalse(a.can(86405))
        self.assertTrue(a.can(86406))
        self.assertTrue(a.can(18, obtained=12, display=True))
        self.assertRaises(ValueError, a.reply, 18, True)
        end = a.reply(18, True, obtained=12, display=True)
        self.assertTrue(end.finished)
        self.assertFalse(end.can(99999))
        self.assertRaises(ValueError, story.Appeal, False, 1)
        self.assertFalse(
            story.Appeal(True, shown=True)
            .reply(6, False)
            .can(18, obtained=10, display=True)
        )

    def test_two_successes(self):
        first = story.Appeal(True).reply(12, True)
        self.assertFalse(first.finished)
        self.assertTrue(first.can(12))
        self.assertTrue(first.reply(12, True).finished)
        failed = first.reply(18, False)
        self.assertFalse(failed.can(24))
        self.assertTrue(failed.reply(24, True, obtained=22, display=True).finished)

    def test_observations(self):
        story.build()
        turns = data(story.PUBLIC / "turns.csv")
        for q in turns:
            self.assertEqual(int(q["calm"]) + int(q["open"]), int(q["n"]))
            self.assertLessEqual(int(q["early"]), int(q["calm"]))
            if q["who"] == "Ref":
                self.assertEqual(q["surge"], "0")
                self.assertEqual(q["wind"], "0")
            self.assertEqual(q["rankEligible"], "False")
        evidence = data(story.PUBLIC / "new.csv")
        for r in evidence:
            self.assertEqual(F(r["confirmed"]) + F(r["open"]), 1)
            self.assertEqual(F(r["second"]) > 0, r["plan"] == "late")
            self.assertLessEqual(F(r["confirmed"]), F(r["expected"]))
