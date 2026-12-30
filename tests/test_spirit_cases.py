import unittest
from dataclasses import replace
from fractions import Fraction as F

from strength.adventure import mission_registry as missions
from strength.adventure import quest_returns as q
from strength.adventure import spirit_cases as s


class Spirits(unittest.TestCase):
    def test_ward(self):
        self.assertEqual(s.turns(0), sum(F(7, 10) ** k for k in range(1, 11)))
        self.assertEqual(s.turns(0, warded=True), 0)
        self.assertGreater(s.turns(0, after=1), s.turns(0, break_after=1))
        self.assertLess(s.turns(0, after=1), s.turns(0))

    def test_crush(self):
        v = {"mass": 1000, "position": True, "spent": True, "die": 11}
        self.assertEqual(s.crush(**v), "book")
        for alt in (
            {"die": 12},
            {"mass": 999},
            {"position": False},
            {"spent": False},
            {"original": False},
        ):
            self.assertIsNone(s.crush(**(v | alt)))
        self.assertEqual(s.crush(**v, original=False, closed=True), "replacement")

    def test_volunteer(self):
        a = s.Host("A", True, True, 5, controller="D", ward_until=600)
        b = s.Host("B", True, True, 5)
        task = s.Delivery(tuple("1234"), (a, b), "A", 50, 75, 129, "A", True)
        self.assertIsNone(task.resolves())
        self.assertTrue(replace(task, dropped=("D",)).resolves())
        self.assertTrue(replace(task, host="B", shard_holder="B").resolves())
        self.assertIsNone(replace(task, host="B").resolves())
        self.assertIsNone(
            replace(task, host="B", shard_holder="B", ended=128).resolves()
        )
        self.assertRaises(ValueError, replace(task, spirits=tuple("1111")).resolves)
        for alt in (
            {"willing": False},
            {"feet": 10},
            {"immune": True},
            {"visible": False},
            {"humanoid": False},
        ):
            self.assertFalse(replace(a, **alt).available(700, ()))
        self.assertTrue(a.available(600, ()))
        self.assertRaises(ValueError, replace(task, dropped=("A",)).resolves)

    def test_receipts(self):
        ev = q.Transfer("Golden Axe", "party", "Frody", 9, True)
        self.assertEqual(q.physical("axe", "party", [ev], intact=True).low, 1)
        self.assertEqual(q.physical("axe", "party", [], intact=True).low, 0)
        self.assertEqual(
            q.physical("axe", "party", [], intact=True, closed=True).high, 0
        )
        for alt in (
            {"verified": False},
            {"item": "lookalike"},
            {"sender": "stranger"},
        ):
            self.assertRaises(
                ValueError,
                q.physical,
                "axe",
                "party",
                [replace(ev, **alt)],
                intact=True,
            )
        name = q.Account(
            "Errtok", 10, "Golden Vault", frozenset(("voice",)), True, 86410
        )
        args = {"freed": 3, "outside": 6}
        self.assertEqual(q.contract([name], **args).low, F(1, 3))
        self.assertEqual(q.contract([replace(name, whom="Hexalanthe")], **args).low, 0)
        self.assertRaises(ValueError, q.contract, [name, name], **args)
        self.assertRaises(ValueError, q.contract, [replace(name, moment=5)], **args)

    def test_register(self):
        s.run()
        q.report()
        for level, k in (
            (4, "salvage"),
            (4, "rhyme"),
            (6, "axe"),
            (8, "shard"),
            (9, "express"),
            (12, "pages"),
        ):
            self.assertEqual(missions.current(level, k).kind, "pilot")


if __name__ == "__main__":
    unittest.main()
