import unittest
from fractions import Fraction as F
from itertools import permutations

from strength import goldwarren_window
from strength.adventure import hearing_chain as chain
from strength.adventure import hearing_report as book
from strength.adventure import hearing_roles as hr
from strength.adventure import hearing_timeline as path
from strength.adventure.captive_report import data
from strength.adventure.field_challenges import Check
from strength.adventure.hearing_stock import Person, Supply, from_levels


class LegalSupport(unittest.TestCase):
    def setUp(self):
        self.a = Person(Check(-1), Supply(flash=4))
        self.b = Person(Check(10), Supply(grants=4, die=8))
        self.f = Person(Check(-1), Supply(wind=3))
        self.r = Person(Check(2), Supply())
        self.good = hr.Window(1, "ready")

    def test_print_and_levels(self):
        self.assertEqual(
            from_levels({"Bard": 4, "Fighter": 1, "Warlock": 2}, 4, 0),
            Supply(die=6, grants=4),
        )
        self.assertEqual(
            from_levels({"Bard": 5, "Warlock": 2}, 4, 0), Supply(die=8, grants=4)
        )
        self.assertEqual(
            from_levels({"Artificer": 5, "Fighter": 2}, 0, 4), Supply(wind=2)
        )
        self.assertEqual(from_levels({"Artificer": 7}, 0, 4), Supply(flash=4))

    def test_no_self_inspiration_or_illegal_grant(self):
        team = self.b, self.f, self.r, self.r
        self.assertEqual(hr.party(team, self.good).granted, 0)
        team = self.b, self.b, self.f, self.r
        a = hr.party(team, self.good)
        self.assertEqual(a.granted, 1)
        self.assertLess(a.rolled, a.granted)
        for deny in (
            {"hears_or_sees": False},
            {"elapsed": 600},
            {"distance": 61},
            {"bonus": False},
        ):
            self.assertFalse(hr.party(team, self.good._replace(**deny)).granted)
        for positions in permutations(team):
            self.assertEqual(a, hr.party(positions, self.good))
        self.assertEqual(
            hr.party(team, self.good._replace(distance=60, elapsed=599)).granted, 1
        )

    def test_flash_is_after_failure_even_if_it_still_fails(self):
        team = self.r, self.a, self.f, self.r
        original = hr.party(team, hr.Window(1, "checks"))
        for window in (
            self.good._replace(reaction=False),
            self.good._replace(distance=31),
            self.good._replace(sight=False),
        ):
            self.assertEqual(hr.party(team, window), original)
        entry = hr.party(team, self.good._replace(distance=30))
        self.assertEqual(entry.flash, 1 - original.success)
        self.assertGreater(entry.flash, entry.success - original.success)
        self.assertGreater(
            hr.party((self.a,) * 4, self.good._replace(sight=False)).flash, 0
        )

    def test_wind_only_on_success_and_no_extra_charges(self):
        result = hr.party((self.f,) * 4, self.good)
        self.assertGreater(result.tactical, result.wind)
        self.assertEqual(
            result.success - hr.party((self.f,) * 4, hr.Window(1, "checks")).success,
            result.wind,
        )
        ready = (self.b, self.a, self.f, self.r)
        store = chain.resources(ready, True)
        reactions = list(chain.respond(ready, 0, (0,), store, advantage=False, dc=14))
        for weight, won, after, paid in reactions:
            self.assertEqual(len(after.reactions) + paid["react"], 1)
        with self.assertRaises(ValueError):
            chain.remove((), 0)

    def test_unused_die_expires_and_is_not_transferable(self):
        group = (self.r, self.b, self.r, self.r)
        funds = chain.resources(group, True)
        success = next(
            v
            for v in chain.respond(group, 0, (0,), funds, advantage=False, dc=14)
            if v[1] and not v[3]["die"]
        )
        self.assertEqual(success[2].holding, ((0, 8),))

        def use(who, expired):
            return sum(
                q * log["die"]
                for q, _, _, log in chain.respond(
                    group,
                    who,
                    (who,),
                    success[2],
                    advantage=False,
                    dc=12,
                    expired=expired,
                )
            )

        self.assertFalse(use(2, False))
        self.assertFalse(use(0, True))
        self.assertGreater(use(0, False), 0)

    def test_prepared_is_not_enough(self):
        crew = (self.r, self.r, self.r, self.a._replace(supply=Supply(spell="tools")))
        window = hr.Window(1, "guidance")
        self.assertTrue(hr.party(crew, window).guidance)
        for limits in (
            {"contact": False},
            {"tools": False},
            {"concentration": False},
            {"cast": False},
            {"elapsed": 10},
        ):
            self.assertFalse(hr.party(crew, window._replace(**limits)).guidance)
        self.assertEqual(hr.party(crew, window._replace(elapsed=9)).guidance, 1)

    def test_one_conversation_and_no_same_person_repeats(self):
        team = (self.r,) * 4
        p = F(279, 400)
        for n in (1, 2, 4):
            got = hr.party(team, hr.Window(n, "checks"))
            self.assertEqual(got.success, 1 - (1 - p) ** n)
            self.assertEqual(got.questions, sum((1 - p) ** i for i in range(n)))
        a = chain.conversation(team, 1, False, False)
        self.assertEqual((a[0], a[1]), (F(9, 20), F(9 * 11, 400)))
        with self.assertRaises(ValueError):
            hr.party(team, hr.Window(5, "checks"))
        self.assertEqual(chain.timeline("note", F(1, 3)), ((1, F(2, 3)), (2, F(1, 3))))


class Checked(unittest.TestCase):
    def test_full_source_and_assignments(self):
        self.assertEqual(
            book.verify(),
            {"summary": 21, "cases": 11886, "partners": 156, "opposite": 7970},
        )
        tally = data(book.PUBLIC / "summary.csv")
        tab = {(r["voices"], r["method"]): r for r in tally}
        self.assertEqual(
            [tab[str(n), "ready"]["above99"] for n in (1, 2, 4)], ["1", "132", "565"]
        )
        self.assertEqual(tab["4", "ready"]["ceiling"], "1")
        self.assertTrue(all(x["rankEligible"] == "False" for x in tally))

    def test_rollup_and_page(self):
        counts = path.verify()
        self.assertEqual(counts["profiles"], 566)
        self.assertEqual(counts["paths"], 12)
        stage = data(path.PUBLIC / "results.csv.gz")
        self.assertTrue(
            all(
                0 <= F(x["detained"]) <= F(x["admission"]) <= 1
                and F(x["die"]) <= F(x["offer"])
                for x in stage
            )
        )
        self.assertTrue(
            all(
                F(x["admission"]) == F(x["detained"])
                for x in stage
                if x["simbon"] == "1"
            )
        )
        self.assertEqual(
            goldwarren_window.PAGE.read_bytes(), goldwarren_window.render()
        )
