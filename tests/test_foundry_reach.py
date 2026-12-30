from fractions import Fraction as F
from unittest import TestCase

from strength.adventure import foundry_reach as x
from strength.adventure.captive_report import data


class Reach(TestCase):
    def test_walk(self):
        self.assertEqual(x.offer("wild", height=10, shape=1), ("ladder", 50))
        self.assertEqual(x.offer("walk", height=15), ("ladder", 60))
        self.assertIsNone(x.offer("walk", height=20))
        self.assertIsNone(x.offer("walk", height=10, action=False))
        self.assertIsNone(x.offer("wild", height=10, bonus=False, shape=1))
        self.assertIsNone(x.offer("wild", height=10, slot_used=True, shape=1))
        self.assertIsNone(x.offer("wild", height=10, clear=False, shape=1))
        self.assertRaises(ValueError, x.offer, "wild", height=10, incense=True)

    def test_delivery(self):
        self.assertIsNone(x.offer("book", height=10, ladder=False, incense=1000))
        self.assertIsNone(x.offer("chain", height=10, ladder=False, incense=999))
        self.assertEqual(
            x.offer("chain", height=10, ladder=False, incense=1000), ("chain", 1000)
        )
        self.assertEqual(
            x.offer("wild", height=15, ladder=False, shape=1), ("shape", 1)
        )
        self.assertIsNone(x.offer("wild", height=20, shape=1))
        self.assertEqual(x.offer("wild", height=20, stored=True), ("recall", 0))
        self.assertIsNone(x.offer("wild", height=20, stored=True, reaction=False))
        self.assertIsNone(x.offer("wild", height=20, stored=True, room=False))
        self.assertIsNone(x.offer("metamagic", height=10, ladder=False))
        self.assertEqual(
            x.offer("metamagic", height=10, ladder=False, distant=True), ("distant", 1)
        )

    def test_joint_roll(self):
        self.assertEqual(x.before(()), 0)
        self.assertEqual(x.before((2,)), F(171, 400))
        self.assertEqual(
            x.before((2, 2)),
            F(
                sum(
                    max(a, b) + 2 > c + 3
                    for a in range(1, 21)
                    for b in range(1, 21)
                    for c in range(1, 21)
                ),
                8000,
            ),
        )
        self.assertEqual(x.falling(0, False), (1, 0, 0))
        self.assertEqual(x.falling(10, False), (F(1, 2), F(1, 2), 0))
        self.assertEqual(x.falling(20, False), (F(3, 36), F(18, 36), F(15, 36)))
        self.assertEqual(x.falling(20, True), (1, 0, 0))

    def test_offers_not_awards(self):
        x.build()
        links = data(x.PUBLIC / "continued.csv")
        for q in links:
            self.assertLessEqual(int(q["newCast"]), int(q["canAct"]))
            self.assertEqual(int(q["newCast"]), int(q["dash"]) + int(q["reaction"]))
            self.assertEqual(int(q["open"]) + int(q["earlier"]), int(q["n"]))
            self.assertEqual(q["druid2"], q["wizard1"])
            if q["case"] in ("blocked", "noReaction", "beyond"):
                self.assertEqual(q["newCast"], "0")
            self.assertEqual(q["rankEligible"], "False")
        people = data(x.PUBLIC / "route.csv.gz")
        for q in people:
            self.assertEqual(
                sum(F(q[k]) for k in ("up", "dying", "dead")), F(q["opportunity"])
            )
        d, h = x.contrast(people)
        for k, table in (("history.csv", h), ("shifts.csv.gz", d)):
            self.assertEqual(
                data(x.PUBLIC / k), [{a: str(b) for a, b in t.items()} for t in table]
            )
