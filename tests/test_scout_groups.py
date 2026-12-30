from collections import Counter
from fractions import Fraction as F
from unittest import TestCase

from strength.adventure import scout_groups as g
from strength.adventure import scout_policy as leadership
from strength.adventure import scout_reference as expanded
from strength.adventure.captive_report import data


class Scout(TestCase):
    def test_four_checks(self):
        for levels in (6, 7, 11):
            for bonus in (-1, 2, 4, 5, 10, 13):
                card = {
                    "rogue": levels,
                    "trained": ["Stealth", "Investigation", "Perception"],
                    "skill": [bonus] * len(g.cards.index.SKILLS),
                }
                measured = g.tags(card)
                n, successful = expanded.direct(card)
                self.assertEqual(n, 3 * 210 + g.aptitude(measured) * 5)
                self.assertEqual(F(successful, 20**4), g.prod(g.tests(measured)))
        skills = ((13, True), (10, True), (10, True))
        self.assertEqual(g.tests(skills), (1, 1, 1, 1))
        self.assertEqual(
            g.tests(((11, True), (4, True), (13, True))), (1, F(1, 4), F(1, 2), 1)
        )

    def test_evidence(self):
        g.build()
        leadership.build()
        base = data(g.PUBLIC / "roles.csv.gz")
        history = data(leadership.PUBLIC / "positions.csv.gz")
        self.assertEqual(len(base), 547)
        self.assertEqual(sum(F(t["party"]) == 1 for t in base), 10)
        for row in base:
            self.assertEqual(F(row["party"]) - F(row["control"]), F(row["net286"]))
            self.assertEqual(row["rankEligible"], "False")
        self.assertEqual(
            g.summary(
                [
                    {
                        **t,
                        **{
                            n: F(t[n])
                            for n in (
                                "party",
                                "control",
                                "net26",
                                "net52",
                                "net143",
                                "net286",
                            )
                        },
                    }
                    for t in base
                ]
            )[-1]["maxError"],
            0,
        )
        self.assertEqual(sum(F(t["net26"]) * F(t["net286"]) < 0 for t in base), 15)
        self.assertEqual(
            Counter(t["mode"] for t in history if t["opposite"] == "True"),
            {"perception": 66, "balanced": 121},
        )
        for t in history:
            self.assertEqual(F(t["net"]) - F(t["prior"]), F(t["netChange"]))
            self.assertEqual(t["rankEligible"], "False")

    def test_same_input_one_vote(self):
        a = ((13, True), (10, True), (10, True))
        b = ((2, False),) * 3
        for p in leadership.MODES:
            self.assertEqual(leadership.assess((b, a, b, b), p), 1)
            self.assertEqual(leadership.assess((b, b, b, b), p), g.team((b, b, b, b)))
        self.assertRaises(ValueError, leadership.rank, a, "after-results")
