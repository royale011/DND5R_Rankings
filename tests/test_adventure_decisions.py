"""Independent dice endpoints, paired denominators and a real reassigned escort."""

from fractions import Fraction as F
from itertools import combinations_with_replacement, product
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from strength.adventure import decision_policy as policy, decision_trials as roles, decision_days as days
from strength.adventure.field_challenges import Check, probability
from strength.adventure.live_pilot import ROOT


class Decisions(unittest.TestCase):
    def test_compare_before_committing_can_improve_or_worsen_success(self):
        skill = "Perception"
        menu = ((skill, (Check(2), Check(1), Check(5, trained=True), Check(2))),)
        quick = policy.choose(menu, compare=False, practised=True)
        paired = policy.choose(menu, compare=True, practised=True)
        self.assertEqual((quick.seat, quick.aide, paired.seat, paired.aide), (2, None, 0, 2))
        for dc, a, b in ((15, F(11, 20), F(16, 25)), (20, F(3, 10), F(111, 400))):
            self.assertEqual(roles.chain.chance(roles.roll(quick), dc), a)
            self.assertEqual(roles.chain.chance(roles.roll(paired), dc), b)
            self.assertEqual(sum(max(x, y) + 2 >= dc for x, y in product(range(1, 21), repeat=2)), 400 * b)
        self.assertEqual(policy.choose(menu, compare=True, practised=True, assist=False), quick)

    def test_a_reminder_changes_forecasting_only(self):
        party = (Check(3, 10), Check(4), Check(0), Check(1))

        def choice(practised):
            return policy.choose((("Investigation", party),), compare=True, practised=practised)

        self.assertEqual(choice(False).seat, 1)
        self.assertEqual(choice(True).seat, 0)
        self.assertIs(choice(True).check, party[0])
        self.assertEqual(probability(choice(True).check, 13), 1)
        self.assertEqual(probability(choice(False).check, 13), F(3, 5))
        # A passive floor still operates if the group failed to anticipate it.
        team = (Check(5, 10), *party[1:])
        x = policy.choose((("Arcana", team),), compare=False, practised=False)
        self.assertEqual(roles.chain.chance(roles.roll(x), 15), 1)

    def test_no_self_help_or_stacked_advantage(self):
        for roll in (Check(8, advantage=True), Check(8, 20)):
            menu = (("Arcana", (roll, Check(1, trained=True), Check(0), Check(-1))),)
            for compare, practice in product([False, True], repeat=2):
                x = policy.choose(menu, compare=compare, practised=practice)
                self.assertEqual((x.seat, x.aide), (0, None))
        bad = (("Arcana", (Check(1),) * 3),)
        with self.assertRaises(ValueError):
            policy.choose(bad, compare=True, practised=False)
        with self.assertRaises(ValueError):
            policy.choose(menu + menu, compare=False, practised=True)

    def test_carving_replacement_benefits_more_than_the_party(self):
        menu = (("Investigation", (Check(2), Check(0), Check(1), Check(3, trained=True))),)
        a, b = [policy.choose(menu, compare=x, practised=True) for x in (False, True)]
        self.assertEqual((a.seat, b.seat, b.aide), (3, 0, 3))
        self.assertEqual([roles.chain.chance(roles.roll(x), 16) for x in (a, b)], [F(2, 5), F(231, 400)])
        report = roles.summarize((F(32, 75), F(2, 5), F(971, 1800), F(231, 400)))
        self.assertTrue(report["signChange"] and report["netDownWithPartyUp"])
        with self.assertRaises(ValueError):
            list(roles.routes([{"key": "Ref"}] * 2, {}))

    def test_five_endpoints_match_direct_calculation(self):
        # Already weighted differences, including losses.
        pairs = ((F(1, 4), F(-1, 4)), (0, F(1, 3)), (F(-1, 7), F(1, 8)), (F(-1, 3), F(1, 50)))
        extremes = policy.boundaries(pairs)
        for shares in combinations_with_replacement([F(n, 10) for n in range(11)], 4):
            direct = sum((1 - p) * a + p * b for p, (a, b) in zip(shares, pairs, strict=True))
            self.assertEqual(policy.mix(extremes, shares), direct)
        self.assertEqual(policy.boundaries([(F(1, 40), F(1, 40))] * 4), (F(1, 10),) * 5)
        with self.assertRaises(ValueError):
            policy.mix(extremes, (0, 0, 1, 0))
        with self.assertRaises(ValueError):
            policy.boundaries(pairs[:3])

    def test_incomplete_rows_and_paired_error_bounds(self):
        a = {"seed": 2, "lower": "1/2", "upper": "1"}
        b = {"seed": 2, "lower": "3/4", "upper": "3/4"}
        self.assertEqual(days.effects([(a, b)]), ["-1/4", "1/4"])
        with self.assertRaises(ValueError):
            days.effects([(a, {**b, "seed": 3})])
        with self.assertRaises(ValueError):
            days.summarize("3D", [], [2])

    def test_same_visible_goals_and_abilities_for_both_arms(self):
        # The only differences for 2D are a rest decision and willingness to delegate.
        for cases in days.experiments("2D").values():
            self.assertEqual(len(cases), 4)
            worlds = copy.deepcopy(list(cases.values()))
            for row in worlds:
                row["world"]["field"].pop("study")
                row["itinerary"].pop("caster")
            self.assertTrue(all(r == worlds[0] for r in worlds))
        for tag, cases in days.experiments("4B").items():
            self.assertEqual(len({json.dumps(r["world"], sort_keys=True) for r in cases.values()}), 1, tag)


class RealProtection(unittest.TestCase):
    def test_protector_must_match_the_actual_target(self):
        with tempfile.TemporaryDirectory() as work:
            base = Path(work) / "base"
            result = subprocess.run(
                [sys.executable, "-B", "-m", "strength.adventure.breach_edition", "--work", str(base)],
                cwd=ROOT,
                check=True,
                capture_output=True,
                timeout=180,
            )
            self.assertTrue(result.stdout)
            out = Path(work) / "trials"
            out.mkdir()
            bundles = days.setup("3D", base, out)
            case = dict(id="bard", policy="protected-trip", world={"seed": 622391})
            row, _ = days.execute(
                [days.plan.PROGRAMS["3D"], "3D", bundles["bard"]], dict(day="3D", cases=[case])
            )
            self.assertTrue(days.replay.adjudicator.encounter("3D", row)["parts"]["opener"])
            events, deadline = days.replay.days.check_trace("3D", row)
            actual = [e for e in events if e["adapterId"] == "screen"]
            self.assertEqual([e["actorId"] for e in actual], ["Bard"] * 3)
            actual[0]["actorId"] = "Fighter"
            with self.assertRaisesRegex(ValueError, "protection"):
                days.replay.days.verify_breach(row, events, deadline)
