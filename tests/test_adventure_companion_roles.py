"""Adoption of the selected skill template must not affect unrelated seats."""

import tempfile
import unittest
from copy import deepcopy
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import companion_days as days
from strength.adventure import companion_roles as role
from strength.adventure import companion_stress as stress
from strength.adventure import companion_summary as summary
from strength.adventure import companion_verify as verify
from strength.adventure.field_challenges import TRACK


def fixture(level):
    return [
        dict(
            task=day,
            days=[day],
            team=arm,
            kind="day",
            policies=[0, 1, 2, 3],
            seats=["candidate", "reference"],
            seed=seed,
            train=290117,
        )
        for day in range(5 * (days.cold.tier(level) - 1), 5 * days.cold.tier(level))
        for arm in ["mixed", "bard"]
        for seed in [870251, 1208749]
    ]


class TeamChanges(unittest.TestCase):
    def test_different_owners_and_units(self):
        self.assertEqual(role.effect(role.PERSON, 30, 42, -1), 30)
        self.assertEqual(role.effect(role.TEAM, 30, 42, -1), 12)
        self.assertEqual(role.effect(role.TEAM, F(2, 5), F(1, 2), 1), F(-1, 10))
        self.assertEqual(role.effect(role.SPLIT, F(4, 5), F(2, 5), 1), F(4, 5))
        with self.assertRaises(ValueError):
            role.effect("other", 1, 1, 1)
        self.assertEqual(role.measurements(17)[0][1], role.PERSON)
        self.assertEqual(role.measurements(11)[0][1], role.PERSON)
        self.assertEqual(role.measurements(3)[2][2], "focalSector")
        self.assertEqual(role.measurements(7)[0][2], "trunk_help")
        with self.assertRaises(ValueError):
            role.measurements(16)

    def test_split_has_two_operators(self):
        # Two ordinary successes before the lights go out. A changed travel
        # speed alters only that person's distance budget, not the other sector.
        crew = [
            dict(speed=30, skills={k: [15 if k == "Nature" else 2, 1, False, False] for k in TRACK})
            for i in range(4)
        ]
        a, b, both = role.sectors(crew, distance=60)
        self.assertEqual(a, b)
        self.assertEqual(both, a * b)
        crew[0]["speed"] = 60
        new, guide, joint = role.sectors(crew, distance=60)
        self.assertEqual(guide, b)
        self.assertGreater(new, a)
        self.assertGreater(joint, both)

    def test_only_one_person_changes_the_ritual(self):
        self.assertEqual(role.personal_arcana(F(135), F(150), F(40)), 25)
        self.assertEqual(role.personal_arcana(F(130), F(145), F(40)), 25)

    def test_calendar_both_batches_complete_regardless_of_order(self):
        rows = fixture(7)
        self.assertEqual(verify.validate_coordinates(rows[::-1], 7), (1208749, 290117))
        for bad in (rows[:-1], rows[:-1] + [rows[0]], fixture(11)):
            with self.assertRaises(ValueError):
                verify.validate_coordinates(bad, 7)
        for k, v in [
            ("team", "impossible"),
            ("days", [6]),
            ("seed", 1),
            ("train", 870251),
            ("policies", [0]),
            ("seats", ["candidate"]),
        ]:
            bad = deepcopy(rows)
            bad[0][k] = v
            with self.assertRaises(ValueError):
                verify.validate_coordinates(bad, 7)

    def test_foreign_and_duplicate_receipts(self):
        case = ["Fighter", "same", 7]
        p = dict(case=case, source="s", parent="p", engine="v", second=[1208749, 290117])
        rows = [
            dict(rep=i % 2, day=j["task"], seed=j["seed"], train=j["train"], team=j["team"])
            for i, j in enumerate(fixture(7))
        ]
        y = dict(**p, rows=rows, rankingEligible=False)
        verify.verify(y, p)
        for k, v in [
            ("case", ["Wizard", "same", 7]),
            ("engine", "w"),
            ("source", "x"),
            ("parent", "old"),
            ("rankingEligible", True),
            ("rows", rows[:-1] + [rows[0]]),
        ]:
            with self.assertRaises(ValueError):
                verify.verify({**y, k: v}, p)

    def test_net_change_includes_reference_and_is_signed(self):
        v = (0.8,) * 6 + (0.5,) * 6 + (0.9,) * 6 + (0.7,) * 6
        t = summary.stats([v])
        self.assertAlmostEqual(t["net"], 0.2)
        self.assertAlmostEqual(t["direct"], 0.1)
        self.assertAlmostEqual(t["impact"], -0.1)
        self.assertAlmostEqual(t["impact"], t["direct"] - t["shift"])
        with self.assertRaises(ValueError):
            summary.paired({0: [v]})
        with self.assertRaises(ValueError):
            summary.paired({0: [v], 1: [v, v]})

    def test_monitor_rejects_missing_preparation_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "function-engine.json").write_text("{}")
            path = root / stress.ACTORS
            path.parent.mkdir(parents=True)
            path.write_bytes(b"const wanted=[];")
            with self.assertRaises(ValueError):
                stress.disabled(root)

    def test_actual_calendar_ordinary_and_reverse(self):
        with tempfile.TemporaryDirectory() as tmp, days.cold.Cold(Path(tmp)) as ctx:
            result = days.run_case(ctx, ("Fighter", "same", 3), Path(tmp), 4, 2, True)
            self.assertFalse(result["rankingEligible"])
            self.assertTrue(result["checkedOrder"])
            self.assertEqual(len(result["rows"]), 20)
            self.assertTrue(any(x["legacy"] != x["declared"] for x in result["rows"]))
            for r in result["rows"]:
                self.assertEqual(len(summary.checked(r, 3)), 24)


class ProxyReadouts(unittest.TestCase):
    def test_sensor_cannot_change_results_or_existing_resource_tallies(self):
        from strength.adventure import companion_signals as audit

        one = {"metrics": [0.4] * 13, "policy": 1, "route": [0, False, False], "costs": {"old": 2}}
        scenario = {actor: deepcopy(one) for actor in ("candidate", "reference")}
        extra = deepcopy(scenario)
        extra["candidate"]["costs"]["witness:assumedTruce"] = 3
        observed = audit.check_pair([scenario], [extra], 4)
        self.assertEqual(observed["candidate"]["assumedTruce"], 3)
        extra["reference"]["metrics"][0] = 0.5
        with self.assertRaises(ValueError):
            audit.check_pair([scenario], [extra], 4)
        extra = deepcopy(scenario)
        extra["reference"]["costs"]["witness:sealed"] = 5
        with self.assertRaises(ValueError):
            audit.check_pair([scenario], [extra], 4)

    def test_actual_calendar_with_receipts_and_unchanged_policy(self):
        from strength.adventure import companion_signals as audit

        with tempfile.TemporaryDirectory() as temp, days.cold.Cold(Path(temp)) as ctx:
            root, spec = days.inputs(ctx, "Fighter", "same", 3, Path(temp), 4, 2)
            prog = days.variant(root)
            jobs = [
                dict(j, helperMode="declared")
                for j in spec["jobs"]
                if j["task"] == 4 and j["team"] == "mixed"
            ]
            req = {**spec, "jobs": jobs}

            def evaluate(program):
                return [
                    days.extract(j, r, 4, 2) for j, r in zip(jobs, days.invoke(program, req), strict=True)
                ]

            samples = evaluate(prog)
            values = audit.check_pair(samples, evaluate(audit.decorate(prog)), 4)
            self.assertIn("reference", values)
            self.assertLessEqual(values["reference"]["withdrew"], 8)
            self.assertEqual(samples, evaluate(stress.disabled(prog)))

    def test_stat_based_helper_retains_identity_and_level(self):
        old = [dict(rank={"Guard": 7}, pb=3, skills={}), dict(rank={"Guide": 7}, pb=3, skills={})]
        actors = deepcopy(old)
        keys = (
            "Athletics",
            "Stealth",
            "Tools",
            "Investigation",
            "Arcana",
            "Perception",
            "Survival",
            "Insight",
            "Persuasion",
            "Deception",
            "Intimidation",
            "Nature",
            "Medicine",
            "Acrobatics",
        )
        for actor, values, seats in zip(
            actors,
            ([6, 2, 2, 0, 0, 1, 1, 1, 0, 0, 0, 0, 1, 2], [1, 6, 6, 1, 1, 5, 5, 2, 0, 0, 0, 1, 2, 3]),
            ({0}, {1, 2, 5, 6}),
        ):
            actor["skills"] = {k: [values[i], 1, False, i in seats] for i, k in enumerate(keys)}
        role.validate_companions(old, actors)
        actors[1]["skills"]["Tools"][0] = 5
        with self.assertRaises(ValueError):
            role.validate_companions(old, actors)

    def test_nonempty_early_entry_and_blank_skill_sets_cannot_be_pooled(self):
        with self.assertRaises(ValueError):
            summary.paired({0: [], 1: []})


class MatchedLevel(unittest.TestCase):
    def test_actual_chapters_and_version_specific_levels(self):
        from strength.adventure.companion_levels import anchors, category

        self.assertEqual(len(anchors()), 25)
        self.assertEqual(category("1B", 2), "scaled")
        self.assertEqual(category("2D", 7), "off")
        self.assertEqual(category("2D", 10), "chapter")
        self.assertEqual(category("3C", 16), "second-mission")
        self.assertEqual(category("4A", 19), "chapter")
        self.assertEqual(category("4A", 17), "off")
        self.assertEqual(category("4C", 18), "off")
        self.assertEqual(category("4D", 20), "open-17")
        self.assertEqual([a["levels"] for a in anchors()["4E"]], [[17], [18], [19], [20]])

    def test_knowledge_grant_and_following_check_remain_distinct(self):
        from strength.adventure.companion_levels import short_exercise
        from strength.adventure.field_challenges import Check

        team = [{"Arcana": Check(2, trained=(i == 0))} for i in range(4)]
        personal, best, helped, recognition = short_exercise(team, "Pool")
        self.assertEqual(recognition, 1)
        self.assertEqual(personal, best)
        self.assertGreater(helped, best)
        self.assertLess(helped, 1)

    def test_power_word_probe_uses_the_actual_19th_level_source(self):
        from strength.adventure import companion_frost as f

        self.assertIn("ICC", f.rules())
        self.assertEqual(len(set(f.CLASSES)), 13)
