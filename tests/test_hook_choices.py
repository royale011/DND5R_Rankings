import unittest
from dataclasses import replace
from fractions import Fraction as F

from strength.adventure import hook_choices as h


class Commissions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.party = h.profiles()

    def test_book_is_not_ritual(self):
        v = h.Mansion(True, "not-returned", 0, 3)
        self.assertFalse(v.observe()["ended"])
        self.assertTrue(replace(v, crystals=4).observe()["ended"])
        self.assertTrue(replace(v, fragment_zero=True).observe()["ended"])
        self.assertRaises(ValueError, replace(v, markos_zero_before_third=True).observe)
        z = replace(
            v, markos="body-returned", rounds=2, markos_zero_before_third=True
        ).observe()
        self.assertTrue(z["home"] and z["familyFundsRaising"] and z["ended"])
        self.assertFalse(z["aliveAtHome"])

    def test_conclusions(self):
        joint = h.Foundry(False, True, True, False)
        self.assertTrue(joint.observe()["endsAffliction"])
        self.assertFalse(joint.observe()["freedByParty"])
        self.assertRaises(ValueError, replace(joint, living_return=True).observe)
        removed = h.Foundry(True, False, False, None)
        self.assertFalse(removed.observe()["endsAffliction"])
        alive = h.Foundry(False, False, False, True, True).observe()
        self.assertTrue(alive["rosa"] and alive["external"] and alive["endsAffliction"])
        self.assertFalse(alive["freedByParty"] or alive["defeated"])
        self.assertRaises(ValueError, replace(removed, help_complete=True).observe)

    def test_spells(self):
        people = self.party
        self.assertEqual({k for k, v in people.items() if v["prepared"]}, {"Druid"})
        self.assertEqual(h.usable(people["Wizard"]), 0)
        self.assertEqual(h.usable(people["Paladin"]), F(12, 20))
        self.assertEqual(h.usable(people["Cleric"]), 1)
        team = [people[k] for k in ("Cleric", "Fighter", "Wizard", "Rogue")]
        self.assertEqual(h.attempt(team, bookcase=False)["opportunity"], 0)
        self.assertEqual(
            h.attempt(team, bookcase=False, briefed=True)["opportunity"], F(9, 20)
        )
        self.assertEqual(
            h.attempt(team, bookcase=True)["opportunity"], F(9, 20) * F(15, 20)
        )
        self.assertEqual(
            h.attempt(team, bookcase=True, alert=True, locket=True)["opportunity"],
            F(9, 20) ** 2 * F(15, 20),
        )
        self.assertEqual(h.attempt(team, bookcase=True, touch=False)["opportunity"], 0)
        team[0] = people["Druid"]
        self.assertEqual(h.attempt(team, bookcase=False, spent=True)["person"], 0)
        self.assertEqual(h.attempt(team, bookcase=False)["opportunity"], F(9, 20))

    def test_npc_clock(self):
        # Failures at exhaustion 3, 4, 5 are 16/20, 18/20, 20/20.
        self.assertEqual(h.patient((False,) * 3), 1 - F(16 * 18, 400))
        self.assertEqual(h.patient((False,) * 3, old=True), 1 - F(3, 4) ** 3)
        self.assertEqual(h.patient((True,) + (False,) * 10, cure_before=1), 1)
        self.assertLess(h.patient((False,) * 8, rest_after=(8,)), F(1, 1000))
        self.assertRaises(ValueError, h.patient, (False,) * 8, cure_before=1)
        self.assertRaises(ValueError, h.patient, (True,) * 12, rest_after=(8, 9))
        self.assertRaises(ValueError, h.patient, (None,))

    def test_records(self):
        h.write()
        self.assertEqual(len(h.data(h.PUBLIC / "history.csv")), 2029)
        ext = h.data(h.PUBLIC / "directions.csv")
        self.assertEqual(len(ext), 139)
        self.assertEqual(
            sum(
                r["known"].startswith("opposite")
                for r in ext
                if r["scope"].startswith("4/")
            ),
            20,
        )
        self.assertEqual(
            sum(
                r["bounds"].startswith("opposite")
                for r in ext
                if r["scope"].startswith("18/")
            ),
            0,
        )


if __name__ == "__main__":
    unittest.main()
