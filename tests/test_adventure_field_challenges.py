"""Independent checks on source, party eligibility, continuation and ownership."""

from copy import deepcopy
from fractions import Fraction as F
from itertools import product
from math import prod
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from unittest import TestCase

from strength.adventure import field_challenges as ck
from strength.adventure import field_costs as costs
from strength.adventure import field_experiments as exp
from strength.adventure import field_followup as use
from strength.adventure import field_magic as tome
from strength.adventure import field_origins as origins
from strength.adventure import field_pacts as pact
from strength.adventure import field_receipts as receipts


def direct(ps):
    both = F(0)
    damage = F(0)
    for hits in product((True, False), repeat=4):
        misses = hits.count(False)
        if misses >= 2:
            weight = prod(p if hit else 1 - p for hit, p in zip(hits, ps))
            both += weight
            damage += weight * {2: 10, 3: 18, 4: 26}[misses]
    return damage, both


def menu(mod):
    return {k: ck.Check(mod) for k in (*ck.TRACK, "Persuasion", "Deception", "Arcana", "Medicine")}


class Field(TestCase):
    def test_sources_still_pinned(self):
        self.assertEqual(len(exp.check_sources()), 64)

    def test_d20_matches_enumeration(self):
        for mod, low, adv, die in product((-2, 3, 12), (1, 10), (True, False), (0, 4, 8)):
            rolls = tuple(product(range(1, 21), repeat=2 if adv else 1))
            successes = sum(
                max(*r, low) + mod + bonus >= 14
                for r in rolls
                for bonus in (range(1, die + 1) if die else (0,))
            )
            self.assertEqual(
                ck.probability(ck.Check(mod, low, adv), 14, die), F(successes, len(rolls) * max(1, die))
            )

    def test_no_skill_natural_critical(self):
        self.assertEqual(ck.probability(ck.Check(-1), 20), 0)
        self.assertEqual(ck.probability(ck.Check(12), 13), 1)
        self.assertEqual(ck.probability(ck.Check(3, 10), 13), 1)
        self.assertNotEqual(ck.passive(ck.Check(3, 10)), 15)

    def test_no_piling_or_untrained_help(self):
        team = [menu(1) for _ in range(4)]
        x = ck.single_task(team, ("Arcana",), 12)
        self.assertEqual((x["help"], x["any"]), (F(1, 2), F(15, 16)))
        team[0]["Arcana"] = ck.Check(5, trained=True)
        self.assertEqual(ck.role(team, ("Arcana",), 12, operator=0)[0], F(7, 10))
        self.assertEqual(ck.role(team, ("Arcana",), 12, operator=1)[0], F(3, 4))
        team[1]["Arcana"] = ck.Check(1, advantage=True)
        self.assertIsNone(ck.role(team, ("Arcana",), 12, operator=1)[3])

    def test_all_assignments_match_enumeration(self):
        self.assertEqual(len(ck.SCHEDULES), 144)
        rng = Random(1402)
        for _ in range(6):
            rows = tuple(tuple(F(rng.randrange(401), 400) for _ in ck.TRACK) for _ in range(4))
            candidates = []
            for choices in product(ck.TRACK, repeat=4):
                if len(set(choices)) != 4 or not {"Nature", "Survival"} <= set(choices):
                    continue
                candidates.append((*direct([r[ck.TRACK.index(k)] for r, k in zip(rows, choices)]), choices))
            self.assertEqual(ck.assign(rows), min(candidates)[-1])

    def test_reassignment_and_hidden_dc(self):
        party = [menu(0) for _ in range(4)]
        party[0]["Nature"] = ck.Check(12)
        party[0]["Survival"] = ck.Check(10)
        party[1]["Nature"] = ck.Check(12)
        party[2]["Investigation"] = ck.Check(11)
        party[3]["Athletics"] = ck.Check(8)
        declared = ck.plan(party)
        self.assertIn("Survival", declared)
        first = ck.forest(party, (90,) * 4, declared)
        second = ck.forest(party, (90,) * 4, declared, 14)
        self.assertGreaterEqual(second["tracking"], first["tracking"])
        self.assertEqual(ck.plan(party), declared)
        with self.assertRaises(ValueError):
            ck.forest(party, (15,) * 4, ("Nature",) * 4)

    def test_risk_at_threshold(self):
        self.assertEqual(ck.risk((F(1, 2),) * 4)[0], F(11, 16))
        self.assertEqual(ck.risk((F(7, 10),) + (F(1, 2),) * 3)[0], F(49, 80))
        self.assertEqual(ck.risk((1,) + (F(1, 2),) * 3)[0], F(1, 2))
        self.assertEqual(ck.risk((0,) * 4), (1, 26))

    def test_stop_after_incapacitation(self):
        team = [menu(-30) for _ in range(4)]
        first = ck.forest(team, (1, 99, 99, 99), ck.FIXED)
        self.assertEqual(first["earlyStop"], 1)
        self.assertEqual(first["raw"], 26)
        full = ck.forest(team, (99,) * 4, ck.FIXED)
        self.assertEqual((full["earlyStop"], full["raw"]), (0, 58))
        self.assertEqual(ck.forest([menu(20) for _ in range(4)], (9,) * 4, ck.FIXED)["unhurt"], 1)

    def test_rescue_matches_distinct_rolls(self):
        rates = (F(1, 2), F(1, 3), F(4, 5), F(1, 7), F(3, 4))
        expected = {n: F(0) for n in range(2, 7)}
        for hits in product((True, False), repeat=5):
            n = next((i for i in range(2, 6) if sum(hits[:i]) >= 2), 6)
            expected[8 - n] += prod(p if b else 1 - p for p, b in zip(rates, hits))
        self.assertEqual(ck.rescue(rates), expected)
        self.assertEqual(ck.rescue((0,) * 5)[2], 1)
        self.assertEqual(ck.rescue((1,) * 5)[6], 1)

    def test_search_movement_and_extra_enemies(self):
        a = [{"speed": 30} for i in range(4)]
        team = [menu(20) for _ in range(4)]
        self.assertEqual(use.recover(a, team), (1, 0))
        self.assertEqual(use.recover(a, team, distance=331), (0, 2))
        self.assertEqual(use.arrival_trials(2, 30, 90), 1)
        self.assertEqual(use.arrival_trials(2, 30, 91), 0)
        self.assertEqual(use.dark_search(ck.Check(1)), F(1, 4))
        self.assertEqual(use.dark_search(ck.Check(1, advantage=True)), F(1, 2))

    def test_limited_wind_after_failure(self):
        s = ck.Check(0)
        # An impossible first test cannot use up the last Second Wind.
        missed = use.tactical(s, 31, s, 20, uses=1, save=False)
        self.assertEqual(missed.second, ck.probability(s, 20, 10))
        take = use.tactical(s, 11, s, 11, uses=1, save=False)
        wait = use.tactical(s, 11, s, 11, uses=1, save=True)
        self.assertGreater(take.first, wait.first)
        self.assertLess(take.second, wait.second)
        self.assertEqual(take.left, (1 - F(11, 40)) ** 2)
        self.assertEqual(use.tactical(s, 11, s, 11, uses=0, save=False).two_successes, F(1, 4))

    def test_inspiration_and_honeyed_words(self):
        bard = dict(inspire=1, rank={"Bard": 7})
        s = ck.Check(0)
        self.assertEqual(use.inspiration(bard, s, 11, 8), (F(29, 40), 1, F(1, 2)))
        for kw in [dict(occupied=True), dict(same=True), dict(distance=61), dict(senses=False)]:
            self.assertEqual(use.inspiration(bard, s, 11, 8, **kw), (F(1, 2), 0, 0))
        self.assertEqual(use.inspiration(bard, s, 11, 8, rounds=600), (F(1, 2), 1, 0))
        self.assertEqual(costs.first_speech(ck.Check(9), permitted=True, ready=True), (F(3, 4), F(1, 4)))

    def test_service_order(self):
        self.assertFalse(use.delivery(30, dash=False, overlap="serial")["delivered"])
        self.assertEqual(use.delivery(30, dash=True, overlap="serial")["accepted"], 54)
        self.assertEqual(use.delivery(30, dash=False, overlap="on-receipt")["accepted"], 78)
        self.assertEqual(use.delivery(30, dash=False, overlap="same-round")["accepted"], 72)
        for model in ("serial", "on-receipt", "same-round"):
            t = use.delivery(25, dash=True, overlap=model)["accepted"]
            for dt in (-1, 0, 1):
                self.assertEqual(
                    use.delivery(25, dash=True, overlap=model, deadline=t + dt)["delivered"], dt > 0
                )

    def test_merge_signature_and_source_stamp(self):
        raw = {"key": "x", "scales": {6: 2, 14: 3}}
        old = {
            "key": "x",
            "f": 0,
            "a": 0,
            "weight": 1,
            "digest": origins.stamp(raw),
            "profile": {"scales": {"14": 3, "6": 2}, "key": "x"},
        }
        fresh = [(0.2, [("a", raw, raw)]), (0.8, [("b", raw, raw)])]
        self.assertEqual(len(list(origins.bind([old], fresh))[0][1]), 2)
        with self.assertRaises(ValueError):
            list(origins.bind([{**old, "weight": 0.8}], fresh))
        with self.assertRaises(ValueError):
            list(origins.bind([{**old, "digest": "x"}], fresh))

    def test_empty_histories_do_not_prove_payment(self):
        x = dict(
            level=5,
            edition=origins.EDITION,
            rankingEligible=False,
            paymentAuthority=False,
            prints={"Test": dict(origin="feat", rank=1, sourceRef={"visibility": "public"})},
            rows=[dict(level=5, found={"Test": dict(opens=[], origin="feat")}, feat=[], registered=0)],
        )
        with self.assertRaises(ValueError):
            list(receipts.verified(x, 5))


class Invocations(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.builds = pact.build_histories()["builds"]

    def test_paid_level_history(self):
        for build in self.builds:
            self.assertEqual(
                [len(x["known"]) for x in build["history"]],
                [1, 3, 3, 3, 5, 5, 6, 6, 7, 7, 7, 8, 8, 8, 9, 9, 9, 10, 10, 10],
            )
        blade = self.builds[0]
        self.assertIsNone(blade["tomeIntent"])
        self.assertNotIn("Devouring Blade|XPHB", {k["invocation"] for k in blade["history"][10]["known"]})
        self.assertIn("Devouring Blade|XPHB", {k["invocation"] for k in blade["history"][11]["known"]})

    def test_legal_replacement_and_no_prerequisite_removal(self):
        x = deepcopy(self.builds[0]["choice"])
        x["levels"][2]["replaced"] = [
            {"out": "Agonizing Blast|XPHB", "in": {"invocation": "Misty Visions|XPHB"}}
        ]
        self.assertEqual(len(pact.validate_history(x)[2]["known"]), 3)
        x["levels"][2]["replaced"] *= 2
        with self.assertRaises(ValueError):
            pact.validate_history(x)
        y = deepcopy(self.builds[0]["choice"])
        y["levels"][5]["replaced"] = [
            {"out": "Pact of the Blade|XPHB", "in": {"invocation": "Misty Visions|XPHB"}}
        ]
        with self.assertRaises(ValueError):
            pact.validate_history(y)

    def test_prerequisites_order_and_duplicate_choices(self):
        for item in ("Devouring Blade", "Lessons of the First Ones", "Pact of the Blade"):
            h = deepcopy(self.builds[0]["choice"])
            h["levels"][1]["gained"][0] = {"invocation": pact.uid(item)}
            with self.assertRaises(ValueError):
                pact.validate_history(h)

    def test_native_book_requires_rest_and_custody(self):
        with TemporaryDirectory() as folder:
            record = tome.execute(Path(folder), self.builds[2], 7)
            self.assertFalse(record["receipt"]["afterTransfer"])
            self.assertEqual(F(record["withGuidance"]) - F(record["noBonus"]), F(1, 8))
            with self.assertRaises(ValueError):
                tome.execute(Path(folder), self.builds[0], 7)


class PairedOutputs(TestCase):
    def test_weighted_only_with_full_mass(self):
        from strength.adventure.field_report import weighted

        self.assertEqual(weighted([(F(1, 4), (F(1),)), (F(3, 4), (F(0),))]), (F(1, 4),))
        for bad in [[(F(1, 2), (F(1),))], [(F(2), (F(0),)), (F(-1), (F(1),))]]:
            with self.assertRaises(ValueError):
                weighted(bad)

    def test_same_faces_replay(self):
        from strength.adventure.field_replay import witnessed

        dice = [1] * 24 + [11, 7] + [6] * 4
        sheets = [menu(0) for _ in range(4)]
        self.assertEqual(witnessed(sheets, ck.FIXED, [99] * 4, dice), (104, 4, 0, 0))
        self.assertEqual(witnessed(sheets, ck.FIXED, [12] * 4, dice), (48, 4, 1, 1))
        self.assertEqual(witnessed(sheets, ck.FIXED, [20] * 4, dice), (80, 4, 1, 1))
        self.assertEqual(witnessed(sheets, ck.FIXED, [25] * 4, dice), (104, 4, 0, 1))

    def test_search_progress_requires_someone_not_everyone(self):
        team = [menu(-22), menu(18), menu(12), menu(1)]
        self.assertEqual(use.recover([{"speed": 30} for _ in range(4)], team), (0, 1))
        with self.assertRaises(ValueError):
            use.recover([{"speed": 30} for _ in range(4)], [team[0]] * 4)

    def test_underlying_benchmark_requires_both_witnesses(self):
        with self.assertRaisesRegex(ValueError, "both level"):
            costs.competitor_checks(None, {"levels": [{"level": 17}]}, None)


class InfluenceConditions(TestCase):
    def test_help_does_not_stack_with_friendly_and_only_cancels_hostile(self):
        s = ck.Check(9)
        for attitude, normal, helped in [
            ("plain", F(1, 2), F(3, 4)),
            ("friendly", F(3, 4), F(3, 4)),
            ("hostile", F(1, 4), F(1, 2)),
        ]:
            self.assertEqual(ck.probability(s, 20, attitude=attitude), normal)
            self.assertEqual(ck.probability(s, 20, help_action=True, attitude=attitude), helped)
        self.assertEqual(
            ck.probability(s._replace(advantage=True), 20, help_action=True, attitude="hostile"), F(1, 2)
        )
        self.assertEqual(ck.probability(ck.Check(3, 10), 13, attitude="hostile"), 1)

    def test_hostile_with_guidance_counts_the_same_bonus_only_once(self):
        result = ck.probability(ck.Check(4), 13, 4, attitude="hostile")
        self.assertEqual(
            result,
            F(
                sum(
                    min(a, b) + 4 + die >= 13
                    for a, b, die in product(range(1, 21), range(1, 21), range(1, 5))
                ),
                1600,
            ),
        )

    def test_background_retry_charge_and_roll_are_different(self):
        speech = ck.Check(10, advantage=True)
        hit = ck.probability(speech, 20)
        self.assertEqual(hit, F(319, 400))
        final, spent = costs.first_speech(speech, permitted=True, ready=True)
        self.assertEqual(final, 1 - F(9, 20) ** 3)
        self.assertLess(spent, 1 - hit)
        self.assertEqual(final - hit, spent)
        self.assertEqual(costs.first_speech(speech, permitted=False, ready=True), (hit, 0))

    def test_captain_and_giant_attitudes_are_encounter_inputs(self):
        self.assertEqual(exp.ATTITUDES, dict(trunk="friendly", gift="hostile", thief="hostile"))
        s = menu(9)
        s.update(Intimidation=ck.Check(9))
        result = ck.single_task([s] * 4, exp.SKILL_TESTS["trunk"][0], 20, exp.ATTITUDES["trunk"])
        self.assertEqual(result["person"], F(3, 4))
        self.assertEqual(result["help"], result["person"])
