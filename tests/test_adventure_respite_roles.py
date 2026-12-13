from fractions import Fraction as F
from itertools import combinations, permutations, product
import unittest

from strength.adventure.field_challenges import Check
from strength.adventure.respite_assignment import choose, outcomes


def seat(athletics, persuasion, intimidation=0):
    return Check(athletics), Check(persuasion), Check(intimidation)


class RespiteAllocation(unittest.TestCase):
    def test_cannot_both_rally_and_lift(self):
        team = (seat(9, 9), seat(2, 8), seat(3, 1), seat(0, 0))
        self.assertEqual(choose(team, 0, "quick"), (0, 1, 2, 1, 3, ()))
        self.assertEqual(choose(team, 0, "compare"), (1, 1, 0, 2, 3, ()))
        self.assertEqual(
            outcomes(team, choose(team, 0, "compare")),
            (F(17, 20), F(18, 20), F(9, 20), F(17 * 18 * 9, 8000)),
        )

    def test_distinct_tools_and_floors(self):
        team = (seat(1, 2, 8), seat(5, 0), seat(1, 0), seat(0, 0))
        self.assertEqual(choose(team, 1, "quick"), (0, 2, 1, 2, 3, (1,)))
        self.assertEqual(choose(team, 1, "compare")[-1], (1,))
        natural = (
            (Check(1), Check(10, 10), Check(1)),
            (Check(5, 1, True), Check(0), Check(0)),
            seat(1, 0),
            seat(0, 0),
        )
        spec = choose(natural, 1, "compare")
        self.assertEqual(spec, (0, 1, 1, 2, 3, (2,)))
        self.assertEqual(
            outcomes(natural, spec)[:3], (1, 1 - F(6, 20) ** 2, 1 - F(13, 20) ** 2)
        )
        self.assertEqual(choose(natural, 0, "compare")[-1], ())

    def test_bad_support_and_unlicensed_plan(self):
        p = (seat(2, 3),) * 4
        for n in [-1, 3, True]:
            with self.assertRaises(ValueError):
                choose(p, n, "quick")
        with self.assertRaises(ValueError):
            choose(p, 0, "oracle")
        with self.assertRaises(ValueError):
            choose(p[:3], 0, "compare")
        for spec in [
            (0, 1, 0, 2, 3, ()),
            (0, 1, 1, 2, 3, (0,)),
            (0, 1, 1, 2, 3, (1, 1)),
            (0, 0, 1, 2, 3, ()),
        ]:
            with self.assertRaises(ValueError):
                outcomes(p, spec)

    def test_reconsider_the_skill_when_the_speaker_changes(self):
        people = (seat(9, 9), seat(2, 0, 8), seat(3, 1), seat(0, 0))
        self.assertEqual(choose(people, 0, "quick"), (0, 1, 2, 1, 3, ()))
        self.assertEqual(choose(people, 0, "compare"), (1, 2, 0, 2, 3, ()))
        innate = (people[0], (Check(5, 1, True), Check(0), Check(0)), *people[2:])
        self.assertEqual(choose(innate, 1, "quick"), (0, 1, 1, 2, 3, (2,)))

    def test_independent_enumeration(self):
        # Enumerate real die faces, not the probability helpers in the module.
        from functools import lru_cache

        @lru_cache(None)
        def dice(skill, tool):
            values = range(1, 21)
            return tuple(
                max(skill.floor, x, y) + skill.modifier
                for x in values
                for y in (values if skill.advantage or tool else [x])
            )

        def expectation(skill, tool):
            rolls = dice(skill, tool)
            return F(sum(rolls), len(rolls))

        teams = [
            (seat(0, 0),) * 4,
            (seat(2, 6, 2), seat(6, 6, 4), seat(6, 2, 10), seat(-3, 3, 0)),
            (
                (Check(0, 10), Check(0), Check(6, 1, True)),
                seat(5, 1),
                seat(4, 5),
                seat(1, 0),
            ),
        ]
        for party, bars in product(teams, range(3)):
            solutions = []
            for face, beam, door, wake in permutations(range(4)):
                for skill in (1, 2):
                    for n in range(bars + 1):
                        for held in combinations([beam, door], n):
                            spec = (face, skill, beam, door, wake, held)
                            values = [
                                expectation(party[x][y], x in held)
                                for x, y in [(face, skill), (beam, 0), (door, 0)]
                            ]
                            solutions.append(
                                ((-sum(values), n, -values[0], -values[1], spec), spec)
                            )
            best = min(solutions)[1]
            self.assertEqual(choose(party, bars, "compare"), best)
            for method in ("quick", "compare"):
                plan = choose(party, bars, method)
                face, k, a, b, other, h = plan
                ps = []
                for player, skill, dc in [(face, k, 12), (a, 0, 12), (b, 0, 15)]:
                    vals = dice(party[player][skill], player in h)
                    ps.append(F(sum(x >= dc for x in vals), len(vals)))
                self.assertEqual(outcomes(party, plan), (*ps, ps[0] * ps[1] * ps[2]))


class Retry(unittest.TestCase):
    def test_safe_check_clocks(self):
        from math import comb
        from strength.adventure.respite_retry import ledger, LIMITS

        guide = Check(7, 1, False, True)
        for n in LIMITS:
            expected = 1 - F(3, 5) ** (n - 1) - (n - 1) * F(2, 5) * F(3, 5) ** (n - 2)
            r = ledger(guide, guide, checks=n, mode="lock", passive=16)
            self.assertEqual((r["locks"], r["joint"]), (expected, expected * F(11, 20)))
            for mode in ["hidden", "aim-high"]:
                # A geometric series for accepted hiding rolls, then an
                # independent binomial count of the remaining lock attempts.
                target = F(13, 20) if mode == "hidden" else F(2, 5)
                total = 0
                for i in range(1, n - 1):
                    pass_watch = F(11, 20) if mode == "hidden" or i == n - 2 else target
                    lock = sum(
                        comb(n - i, j) * F(2, 5) ** j * F(3, 5) ** (n - i - j)
                        for j in range(2, n - i + 1)
                    )
                    total += (1 - target) ** (i - 1) * pass_watch * lock
                self.assertEqual(
                    ledger(guide, guide, checks=n, mode=mode, passive=16)["joint"],
                    total,
                )
            rogue = Check(13, 10, False, True)
            self.assertEqual(
                ledger(rogue, rogue, checks=n, mode="once", passive=16)["joint"], 1
            )
        with self.assertRaises(ValueError):
            ledger(guide, guide, checks=2, mode="lock", passive=16)

    def test_receipt_verification(self):
        from strength.adventure.respite_verify import verify_choices

        self.assertEqual(verify_choices(), 6852)
