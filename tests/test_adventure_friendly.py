"""Test paid reactions, legal origins and paired reports in the same frozen 2E opening."""

import json
import lzma
import unittest
from copy import deepcopy
from fractions import Fraction as F

from strength import friendly_choices as page
from strength.adventure import friendly_check as check
from strength.adventure import friendly_grid as grid
from strength.adventure import friendly_report as report
from strength.adventure import friendly_results as stats
from strength.adventure import grid_policy, rejoin


class Tactics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sample = {}
        inputs = rejoin.frozen()
        wanted = {}
        for name, (program, _, _) in report.SOURCES.items():
            for q in program.cases(inputs):
                if q["retry"] in (2, 12, 24, 42) and q["lane"] == "square":
                    wanted[name, report.digest(q)] = q
        with lzma.open(report.PUBLIC / report.TAPE) as stream:
            for raw in stream:
                name, key, row = json.loads(raw)
                if (name, key) in wanted:
                    q = wanted.pop((name, key))
                    cls.sample[name, q["rule"], q["feature"], q["retry"]] = row | {
                        "q": q
                    }
        if wanted:
            raise ValueError("incomplete sample")

    def sample_for(self, rule, feature="plain", n=2, group="trade"):
        return self.sample[group, rule, feature, n]

    def test_whole_report(self):
        self.assertEqual(report.verify(), {"primary": "square", "quarantined": {}})
        self.assertEqual(page.PAGE.read_bytes(), page.render())
        self.assertEqual(len(report.data(report.PUBLIC / "visits.csv.gz")), 1024)
        self.assertEqual(len(report.data(report.PUBLIC / "pairs.csv.gz")), 768)
        self.assertEqual(len(report.data(report.PUBLIC / "summary.csv")), 96)

    def test_permission_and_safe_point_are_different(self):
        edge = self.sample_for("edge")
        risk = self.sample_for("risk")
        spare = self.sample_for("spare")
        side = self.sample_for("flank", group="flank")
        for x in (spare, edge, risk, side):
            check.geometry("square", None, x)
        self.assertEqual(
            [v["changes"][0]["name"] for v in (spare, risk, side, edge)],
            ["Scorching Ray"] + ["Fireball"] * 3,
        )
        self.assertEqual(
            [
                len(v["changes"][0]["decision"]["options"])
                for v in (spare, risk, side, edge)
            ],
            [1, 1, 2, 2],
        )
        self.assertEqual(side["originProof"][0]["cluster"], ["wizard", "warlock"])
        self.assertNotIn("west-0", grid.vertices("square", edge)[0]["near"])
        self.assertEqual(grid.vertices("square", risk)[0]["near"], ["west-0"])
        bad = deepcopy(side)
        bad["originProof"][0]["vertex"][0] += 5
        with self.assertRaises(grid_policy.RangeConflict):
            check.geometry("square", None, bad)

    def test_discrimination_isnt_raw_difficulty(self):
        ref = self.sample_for("risk")
        x = self.sample_for("risk", "diviner")
        pair = stats.paired(stats.measure(ref), stats.measure(x))
        self.assertEqual(
            (pair["more"], pair["less"], pair["lower"], pair["upper"]), (1, 0, 0, 1)
        )
        other = self.sample_for("edge", "diviner")
        self.assertFalse(stats.early(other))
        with self.assertRaises(ValueError):
            stats.paired(stats.measure(ref), stats.measure(other))

    def test_portent_and_pact_slot(self):
        v = deepcopy(self.sample_for("risk", "diviner"))
        event = next(x for x in v["contest"] if x["kind"] == "proxy-answer")
        self.assertEqual(
            (event["face"], event["hero"], event["after"][4]), (8, "warlock", 1)
        )
        self.assertEqual(event["until"] - event["at"], 60)
        activation = next(x for x in v["changes"] if x["kind"] == "option-portent")
        activation["beforeSave"] = False
        with self.assertRaises(ValueError):
            check.spells(v)
        other = deepcopy(self.sample_for("risk"))
        first = next(x for x in other["contest"] if x["kind"] == "proxy-answer")
        first["face"] = 8
        with self.assertRaises(ValueError):
            check.spells(other)

    def test_dark_luck_only_one_eligible_roll(self):
        v = deepcopy(self.sample_for("risk", "fiend", 24))
        luck = next(x for x in v["changes"] if x["kind"] == "option-luck")
        self.assertEqual((luck["first"], luck["extra"]), (13, 6))
        self.assertEqual(v["actors"][2][1], 7)
        self.assertEqual(v["stop"], "requested")
        a = stats.paired(stats.measure(self.sample_for("risk", n=24)), stats.measure(v))
        self.assertEqual((a["gain"], a["deathDelta"]), (0, 1))
        v["changes"].append(luck)
        with self.assertRaises(ValueError):
            check.spells(v)

    def test_cantrip_and_weapon_transition(self):
        v = deepcopy(self.sample_for("spare", "evoker", 24))
        other = self.sample_for("spare", n=24)
        self.assertTrue(any(e["at"] < 20000 for e in other["edges"]))
        self.assertFalse(any(e["at"] < 20000 for e in v["edges"]))
        self.assertTrue(stats.early(v) and stats.early(other))
        next(x for x in v["changes"] if x["kind"] == "option-potent")["half"] += 1
        with self.assertRaises(ValueError):
            check.spells(v)

    def test_screening_changes_the_rogue_attack(self):
        risk = self.sample_for("risk", n=42)
        far = self.sample_for("edge", n=42)
        shots = stats.summarize_decisions([risk, far])
        self.assertEqual([x["wightLost"] for x in shots], [1, 0])
        self.assertEqual([x["advantage"] for x in shots], [1, 0])
        self.assertEqual([x["sneak"] for x in shots], [1, 0])
        self.assertEqual([x["shotDamage"] for x in shots], [27, 0])
        self.assertEqual(stats.shot_at_22()["pinned"], "0")
        self.assertAlmostEqual(float(F(stats.shot_at_22()["advantage"])), 0.73260987218)
        self.assertTrue(stats.early(risk))
        self.assertFalse(stats.early(far))

    def test_first_save_stress_is_conditional(self):
        rows = report.data(report.PUBLIC / "healthy.csv")
        self.assertEqual(len(rows), 30)
        self.assertEqual(sum(int(x["support"]) for x in rows), 10)
        self.assertEqual(len({r["retry"] for r in rows}), 5)
        self.assertTrue(
            all(
                2 * int(x["initial"]) > 45
                and int(x["oldFace"]) <= 13
                and x["representative"] == "14"
                for x in rows
            )
        )

    def test_rogue_can_take_over_watch_without_a_free_turn(self):
        rows = report.data(report.PUBLIC / "healthy.csv")
        pair = [
            x
            for x in rows
            if x["mode"] == "square" and x["rule"] == "risk" and x["retry"] == "59"
        ]
        self.assertEqual(
            [(x["support"], x["full"]) for x in pair], [("0", "0"), ("1", "1")]
        )

    def test_wight_is_not_immune_to_fire(self):
        self.assertGreater(stats.wight_chance(15), F(9, 10))
        self.assertLess(stats.wight_chance(30), F(1, 2))
        self.assertGreater(stats.wight_chance(24), stats.wight_chance(30))
        with self.assertRaises(ValueError):
            stats.wight_chance(0)

    def test_half_cell_and_cast_range(self):
        self.assertGreater(grid.fraction(17.5, 7.5), 0.5)
        self.assertLess(grid.fraction(17.5, 12.5), 0.5)
        with self.assertRaises(ValueError):
            grid.fraction(20, 0)
        self.assertEqual(grid.range_cost("square", (-30, 0), (7.5, -17.5)), 40)
        self.assertEqual(grid.range_cost("alternating", (-30, 0), (7.5, -17.5)), 50)
        rows = list(grid.footprints())
        self.assertEqual(len(rows), 56)
        self.assertEqual(sum(r["best"] == 3 for r in rows), 8)
        self.assertEqual(sum(r["best"] == 2 for r in rows), 48)

    def test_control_replays_are_not_extra_samples(self):
        x = self.sample_for("risk", "plain")
        y = self.sample_for("risk", "plain", group="flank")
        report.check_extra(x)
        report.same_branch(y, x)
        bad = deepcopy(y)
        bad["actors"][0][1] += 1
        with self.assertRaises(ValueError):
            report.same_branch(bad, x)

    def test_dice_and_unobserved_roles(self):
        v = deepcopy(self.sample_for("risk", "fiend", 24))
        roll = next(
            z for e in v["contest"] for z in e.get("checks", []) if z.get("extra")
        )
        roll["extra"] = 0
        with self.assertRaises(ValueError):
            check.spells(v)
        v = deepcopy(self.sample_for("spare"))
        next(x for x in v["changes"] if x["kind"] == "option-aim")["decision"]["seen"][
            0
        ]["hp"] = 1
        with self.assertRaises(ValueError):
            check.geometry("square", None, v)
        with self.assertRaises(ValueError):
            grid.fraction(17, 20)

    def test_analytic_first_window(self):
        p = stats.first_spell()
        self.assertEqual(F(p["warlockBaseSave"]), F(9, 100))
        self.assertEqual(F(p["warlockWithLuck"]), F(51, 160))
        self.assertEqual(F(p["changeFirstSave"]), F(1281, 16000))
        self.assertEqual(F(p["extraOnCantripMiss"]), F(21, 4))
