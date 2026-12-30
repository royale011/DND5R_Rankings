import unittest
from dataclasses import replace
from fractions import Fraction as F

from strength.adventure import hollow_rulings as case
from strength.adventure import hook_choices as h
from strength.adventure import mission_registry as m


class Separation(unittest.TestCase):
    def test_explicit_only(self):
        case.record()
        self.assertEqual(
            {v["spell"] for v in case.rows()["effects"] if v["listedWindow"]},
            set(case.SPECIAL),
        )
        for spell in case.SPECIAL:
            x = case.Attempt(spell, True, True)
            for ruling in (False, True):
                self.assertEqual(x.resolve(possession=ruling), "separate-300")
                self.assertEqual(
                    replace(x, touch=False).resolve(possession=ruling), "no-contact"
                )
            self.assertTrue(
                case.separation(spell, 10, 309, outside_confirmed=True, host_alive=True)
            )
            self.assertFalse(
                case.separation(spell, 10, 310, outside_confirmed=True, host_alive=True)
            )
            self.assertFalse(
                case.separation(
                    spell, 10, 285, outside_confirmed=True, host_alive=False
                )
            )
        self.assertRaises(
            ValueError,
            case.separation,
            case.BREAK,
            0,
            100,
            outside_confirmed=True,
            host_alive=True,
        )

    def test_ward_does_not_start_a_save(self):
        ward = case.Attempt(case.WARD, True, True, True, True, True)
        effect = ward.resolve(possession=True)
        self.assertEqual(effect, "ward-only")
        now = case.actor_control(
            effect, current=True, will_repossess=False, new_save=False
        )
        self.assertFalse(any(now.values()))
        self.assertTrue(
            case.actor_control(
                effect, current=True, will_repossess=False, new_save=True
            )["advantage"]
        )
        self.assertTrue(
            case.actor_control(
                effect, current=False, will_repossess=True, new_save=False
            )["blockNew"]
        )
        for arg in (
            {"willing": False},
            {"holy_water_spent": False},
            {"touch": False},
        ):
            self.assertEqual(
                replace(ward, **arg).resolve(possession=True), "missing-requirement"
            )
        self.assertEqual(replace(ward, elapsed=600).resolve(possession=True), "expired")
        self.assertEqual(
            replace(ward, paid=False).resolve(possession=True), "no-source"
        )

    def test_extra_use(self):
        v = case.Attempt(
            case.BREAK, True, True, concentrating=True, second_action=True, elapsed=6
        )
        self.assertEqual(v.resolve(possession=True), "ends-possession")
        self.assertEqual(v.resolve(possession=False), "unproved-classification")
        for args in (
            {"touch": False},
            {"concentrating": False},
            {"second_action": False},
            {"elapsed": 60},
        ):
            self.assertEqual(replace(v, **args).resolve(possession=True), "no-break")
        self.assertEqual(
            case.Attempt("Hallow", True, False, inside=True).resolve(possession=True),
            "while-inside",
        )
        self.assertEqual(
            case.Attempt("Dispel Magic", True, False).resolve(possession=True),
            "no-separation-proof",
        )

    def test_both(self):
        direct = h.Foundry(True, True, False, True)
        proxy = h.Foundry(False, False, False, True, True)
        death = h.Foundry(False, True, True, False)
        self.assertRaises(ValueError, case.for_both, direct)
        self.assertEqual(
            case.for_both(direct, witnessed_separate_kill=True), case.Span.point(F(1))
        )
        self.assertEqual(case.for_both(proxy), case.Span.point(F(3, 4)))
        self.assertEqual(case.for_both(death), case.Span.point(F(1, 2)))
        self.assertEqual(
            case.for_both(replace(proxy, help_complete=False), open_help=True),
            case.Span(F(1, 2), 1),
        )
        self.assertRaises(
            ValueError, case.prices, ends=True, defeated=True, delivered=True
        )
        self.assertEqual(
            m.current(4, "hollow").value(
                {"delivered": True, "defeated": False, "ends": True}
            ),
            case.for_both(proxy),
        )
        self.assertEqual(
            m.current(3, "codex").value({"book": True}), case.Span.point(F(1))
        )


if __name__ == "__main__":
    unittest.main()
