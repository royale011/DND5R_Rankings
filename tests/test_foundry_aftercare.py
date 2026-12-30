from dataclasses import replace
from fractions import Fraction as F
from unittest import TestCase

from strength.adventure import foundry_aftercare as care
from strength.adventure.captive_report import data


class SeparateCare(TestCase):
    def test_guard_and_slots(self):
        row = {
            "patients": "Wizard",
            "priorPatient": "Fighter",
            "keeper": "Rogue",
            "stable": "1",
            "priorStable": "1",
            "learned": "300",
            "cast": "255",
            "slot1": "1",
            "slot2": "1",
            "seed": "9",
            "lifted": "True",
        }
        paid = care.ready(row, "treat")
        self.assertEqual(
            [paid[k] for k in ("low", "high", "left", "latest")], [1, 1, 0, 372]
        )
        self.assertTrue(paid["ready"])
        self.assertFalse(care.ready(row, "treat", visible=False)["ready"])
        short = dict(row, slot1="0")
        self.assertFalse(care.ready(short, "treat")["ready"])
        self.assertTrue(care.ready(short, "treatWait", safe_hours=4)["ready"])
        self.assertTrue(care.ready(short, "guard")["guard"])
        self.assertFalse(care.ready(row, "wait")["ready"])
        self.assertRaises(ValueError, care.ready, dict(row, keeper="Wizard"), "guard")
        self.assertRaises(ValueError, care.ready, dict(row, lifted="False"), "wait")
        self.assertRaises(ValueError, care.ready, dict(row, slot2="-1"), "treat")

    def test_no_borrowed_rest(self):
        z = care.home
        self.assertEqual(z.ask(7, 0, 4000, z.TRIP, 0), (0, None, None))
        self.assertEqual(
            z.ask(7, 0, 4000, replace(z.TRIP, rest_verified=True), 0), (0, 3600, 4006)
        )
        self.assertEqual(z.ask(7, 0, 4000, z.TRIP, 1)[0], 1)
        self.assertEqual(
            z.ask(7, 0, 3600, replace(z.TRIP, rest_verified=True), 1)[0], 0
        )
        self.assertRaises(ValueError, z.ask, 7, 60, 30, z.TRIP, 10)

    def test_coverage(self):
        care.build()
        tab = data(care.PUBLIC / "care.csv")
        groups = {}
        for t in tab:
            self.assertEqual(t["rankEligible"], "False")
            self.assertEqual(F(t["earned"]), F(int(t["won"]) + int(t["handed"]), 2))
            self.assertEqual(int(t["handed"]) + int(t["unresolved"]), int(t["n"]))
            group = tuple(t[k] for k in ("entry", "arm", "mode", "batch"))
            groups.setdefault(group, {})[t["plan"], int(t["hours"])] = t
        self.assertEqual(len(groups), 24)
        for table in groups.values():
            self.assertEqual(len(table), 6)
            times = [int(table["wait", t]["handed"]) for t in (1, 2, 4)]
            self.assertEqual(times, sorted(times))
            self.assertEqual(
                len(
                    {
                        sum(int(t[k]) for k in ("low", "high", "left"))
                        for t in table.values()
                    }
                ),
                1,
            )
            self.assertEqual(
                table["guard", 0]["keeper"], table["guard", 0]["withPatient"]
            )
        test = groups["ranged", "separate", "square", "2"]
        self.assertEqual(
            [int(test["wait", k]["handed"]) for k in (1, 2, 4)], [314, 360, 467]
        )
        self.assertEqual(test["treat", 0]["handed"], "441")
        self.assertEqual(test["treatWait", 4]["handed"], "467")
