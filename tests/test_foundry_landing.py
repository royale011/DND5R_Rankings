import unittest
from collections import Counter
from fractions import Fraction as F

from strength.adventure import foundry_landing as x
from strength.adventure.captive_report import data
from strength.adventure.grid_policy import RangeConflict
from strength.adventure.rescue_targets import Casualty
from strength.score_ranges import Span


class Landing(unittest.TestCase):
    def test_contracts(self):
        note = x.Commission(
            1, 5, separated=40, destroyed=55, delivered=200, outside_observed=True
        )
        self.assertEqual(note.report(39), Span(0, 1))
        self.assertEqual(note.report(55), Span(F(1, 2), 1))
        self.assertEqual(note.report(200), Span.point(F(1)))
        for when in (None, 1, 2, 40):
            self.assertEqual(
                x.Commission(1, when, delivered=2).report(2), Span(F(1, 2), 1)
            )
            self.assertEqual(
                x.Commission(1, when, destroyed=2, died_under_control=2).report(2),
                Span.point(F(1, 2)),
            )
        with self.assertRaises(ValueError):
            x.Commission(None, 1, delivered=2).report(2)
        with self.assertRaises(ValueError):
            x.Commission(1, None, delivered=0).report(2)
        with self.assertRaises(ValueError):
            x.Commission(1, 0).report(2)
        with self.assertRaises(ValueError):
            x.Commission(1, 1, delivered=200, external=20).report(201)
        with self.assertRaises(ValueError):
            x.Commission(
                1, 1, separated=10, destroyed=310, outside_observed=True
            ).report(310)
        with self.assertRaises(ValueError):
            x.Commission(
                1, 1, separated=10, destroyed=12, died_under_control=12
            ).report(66)
        self.assertEqual(
            x.Commission(1, 1, destroyed=300, died_under_control=300).report(300),
            Span.point(F(1, 2)),
        )

    def test_late_help(self):
        z = x.Commission(1, 1, delivered=125, external=500, help_only=True)
        self.assertEqual(z.report(150), Span(F(1, 2), F(3, 4)))
        self.assertEqual(z.report(500), Span.point(F(3, 4)))
        self.assertEqual(
            x.Commission(1, 1, delivered=125).report(150), Span(F(1, 2), 1)
        )
        stable = {"protected": F(1), "stableAtZero": F(), "dead": F()}
        self.assertEqual(x.conditional(stable, F(1, 2), F(1, 2), elapsed=3540), (0, 1))

    def test_falling_is_not_immediate_death(self):
        for n in range(1, 13):
            q = Casualty(78, 1, True)
            q.harm(n)
            self.assertTrue(q.dying)
            self.assertEqual(q.failed, 0)
            q.death_save(20)
            self.assertEqual(q.hp, 1)
        self.assertEqual(x.assisted(F(0)), x.Outcomes(F(1), F(), F()))
        self.assertEqual(x.assisted(F(0), True).awake, F(1, 20))
        self.assertEqual(
            x.assisted(F(1)), x.Outcomes(F(331, 800), F(3239, 8000), F(1451, 8000))
        )
        self.assertEqual(x.branch((False, False, False, False, 2), "noSaves")[2], 1)

    def test_swing(self):
        for hp in range(1, 20):
            hits = sum(
                roll >= 7 and (a + (b if roll == 20 else 0) + 4) >= hp
                for a in range(1, 7)
                for b in range(1, 7)
                for roll in range(1, 21)
            )
            self.assertEqual(x.melee(hp), F(hits, 720))
        self.assertEqual(x.sites()["primary"], "square")
        with self.assertRaises(RangeConflict):
            x.spot("square", 15, {"ledge": (1, 10, 2)})

    def test_effects_not_summed(self):
        x.verify()
        amounts = data(x.PUBLIC / "offers.csv.gz")
        for t in amounts:
            self.assertEqual(t["rankEligible"], "False")
            self.assertEqual(sum(F(t[k]) for k in x.KEYS[:4]), 1)
            self.assertLessEqual(F(t["intactAndSpell"]), F(t["safeAndSpell"]))
            self.assertLessEqual(F(t["safeAndSpell"]), F(t["contactSpell"]))
        rows = data(x.PUBLIC / "opening.csv")
        by = Counter()
        for v in rows:
            if v["batch"] != "0":
                by[v["mode"], v["position"], v["hp"]] += int(v["defeated"])
        for v in rows:
            if v["batch"] == "0":
                self.assertEqual(
                    by[v["mode"], v["position"], v["hp"]], int(v["defeated"])
                )
                self.assertEqual(int(v["beforeWind"]) + int(v["wind"]), int(v["n"]))
        self.assertTrue(
            all(t["rankEligible"] == "False" for t in data(x.PUBLIC / "carry.csv.gz"))
        )
