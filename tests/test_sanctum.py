"""Receipts for the new primary 4E.18 branches and the independently matched exercise."""

import json
import unittest
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction as F

from strength.adventure import grid_policy as grid
from strength.adventure import sanctuary_branch as goal
from strength.adventure import sanctum_bridge as bridge
from strength.adventure import sanctum_clash as clash
from strength.adventure import sanctum_report as report
from strength.adventure import sanctum_rescue as rescue
from strength.adventure import sanctum_study as replay
from strength.adventure import sanctum_watch as watch
from strength.adventure.captive_report import data
from strength.adventure.validation import digest, encode


class Roles(unittest.TestCase):
    def test_choices_precede_theft(self):
        for plan, expected in zip(watch.Custody, (0, 4, 4, 1, 1), strict=True):
            loose = watch.Intent(plan, 2)
            self.assertEqual(len(loose.present), expected)
            self.assertEqual(loose.present, replace(loose, suspects=True).present)
            if expected:
                self.assertEqual(watch.opening(loose, observed_post=True), "waiting")
                self.assertEqual(watch.opening(loose, observed_post=False), "contest")
                self.assertEqual(
                    watch.opening(loose, observed_post=True, attempts_anyway=True),
                    "contest",
                )
            else:
                self.assertEqual(
                    watch.opening(loose, observed_post=False), "printed-theft"
                )
                self.assertRaises(ValueError, watch.opening, loose, observed_post=True)
        self.assertRaises(ValueError, watch.Intent, watch.Custody.KEEP, False)

    def test_interruption(self):
        start = watch.Watch(2, 20, 3620, ((2400, "stand-watch"),))
        self.assertTrue(start.finishes())
        self.assertFalse(replace(start, hp=0).finishes())
        self.assertFalse(replace(start, ended=3619).finishes())
        for kind in ("travel", "hurt", "noncantrip", "initiative"):
            self.assertFalse(replace(start, interruptions=((3619, kind),)).finishes())
            self.assertTrue(replace(start, interruptions=((3620, kind),)).finishes())
        self.assertRaises(
            ValueError, replace(start, interruptions=((24, "unknown"),)).finishes
        )

    def test_map_decision(self):
        runs = {
            mode: {"route": [("theft", watch.geometry(mode)[-1])] * report.N}
            for mode in grid.MODES
        }
        self.assertEqual(grid.choose(runs, report.geometry)["primary"], "square")
        runs["square"]["route"][7] = ("theft", 50)
        self.assertEqual(grid.choose(runs, report.geometry)["primary"], "alternating")
        runs["alternating"]["route"][7] = ("theft", 50)
        self.assertRaises(grid.RangeConflict, grid.choose, runs, report.geometry)
        self.assertRaises(ValueError, watch.walk, "square", (watch.KAS, watch.DESK))
        self.assertRaises(ValueError, watch.walk, "square", (watch.KAS, watch.PATH[-1]))

    def test_item_supply(self):
        spec = clash.Condition(
            "square",
            "guard",
            swords=False,
            loan=("rapier", "other", "unknown", "unknown"),
        )
        first = clash.Meeting(123, spec)
        self.assertEqual([p.bonus for p in first.people], [2, 0, 0, 0])
        self.assertRaises(ValueError, replace, spec, swords=True)
        self.assertRaises(ValueError, replace, spec, enchant=1)
        self.assertRaises(
            ValueError, replace, spec, loan=("rapier", "rapier", "rapier", "unused")
        )
        self.assertEqual(
            clash.Meeting.weapon(replace(spec, substitute=0, hand_down=False), 0), 0
        )
        self.assertEqual(first.people[3].slots[0], 3)
        self.assertRaises(ValueError, first.people[3].pay, "Shield", 1, "before-watch")
        self.assertRaises(ValueError, first.people[3].pay, "Unprepared Spell", 1, 2)

    def test_receipts_not_assumptions(self):
        proof = goal.Trail("Rogue", "footprints", 5, 20, 23, 239, True)
        e = goal.Sanctuary(False, None, False, True, False, False, proof)
        self.assertEqual(e.measure().low, F(7, 10))
        self.assertTrue(e.followed and not e.prevented)
        self.assertIsNone(e.measure(False))
        self.assertEqual(replace(e, heard_malaina=True).measure().low, 1)
        for weak in (
            None,
            replace(proof, lead="battle"),
            replace(proof, destination_verified=False),
        ):
            branch = replace(e, empty_trail=weak)
            self.assertEqual(branch.measure().low, 0)
            self.assertRaises(ValueError, goal.Passage(branch, True).evidence)
        for k in ("secured_rod", "defeated_here", "carried_away"):
            self.assertRaises(ValueError, replace, e, **{k: k != "secured_rod"})
        self.assertRaises(ValueError, replace, proof, confirmation=255)
        self.assertRaises(ValueError, replace, proof, departure=False)
        self.assertRaises(ValueError, goal.Passage(e, False).evidence)
        self.assertIsNone(goal.Passage(e, True).evidence())

    def test_handoff_and_aid(self):
        spec = clash.Condition("square", "guard")
        won, _ = replay.run_one(spec, 43711000)
        self.assertEqual(won[0], "spoke")
        self.assertTrue(won[4] and won[5]["relay"])
        self.assertEqual(won[2], 21)
        self.assertRaises(ValueError, rescue.rally, 43711000, spec, won)
        stolen, _ = replay.run_one(spec, 43973037)
        self.assertEqual(stolen[0], "theft")
        self.assertEqual(stolen[3], "Kas")
        paid = rescue.rally(43973037, spec, stolen)
        self.assertTrue(paid["ready"])
        self.assertTrue(any(step[2] == "Healing Word" for step in paid["journal"]))
        self.assertGreater(paid["seconds"], stolen[1] * 6)
        self.assertEqual(paid["source"], digest(stolen))
        dup = deepcopy(stolen)
        dup[7][3][5][0] += 1
        self.assertRaises(ValueError, rescue.rally, 43973037, spec, dup)
        self.assertRaises(
            ValueError, rescue.rally, 43973037, replace(spec, substitute=1), stolen
        )
        held, _ = replay.run_one(replace(spec, plan="loose"), 43711007)
        self.assertEqual(held[0], "contained")
        self.assertFalse(held[4])

    def test_fresh_replay(self):
        v = report.audit()
        self.assertEqual(v["grid"], {"primary": "square", "quarantined": {}})
        self.assertEqual(v["contacts"], 216064)
        for seed, line, plan, why, steps, row in json.loads(
            (report.PUBLIC / "samples.json").read_bytes()
        ):
            (spec,) = [
                q
                for label, q in report.route.CASES
                if label == line
                and q.mode == "square"
                and q.plan == plan
                and q.substitute == -1
            ]
            outcome, journal = replay.run_one(spec, seed, True)
            self.assertEqual(outcome[0], why)
            self.assertEqual(encode([journal, outcome]), encode([steps, row]))
        for i in (0, report.N - 1):
            support = data(report.PUBLIC / "starts.csv")[i]
            self.assertEqual(support["digest"], digest(replay.replay(i)[1]))

    def test_comparison(self):
        values = data(report.PUBLIC / "effects.csv")
        self.assertEqual(len(values), 120)
        for row in values:
            self.assertEqual(
                int(row["confirmedA"]) + int(row["openA"]), int(row["fivePerSeed"])
            )
            self.assertLessEqual(int(row["withoutEmptyA"]), int(row["confirmedA"]))
            self.assertLessEqual(int(row["minNet"]), int(row["maxNet"]))
        for row in data(report.PUBLIC / "bridge.csv"):
            self.assertEqual(
                sum(int(row[k]) for k in ("carry", "separate", "pending")), report.N
            )
            self.assertEqual(int(row["automaticCredit"]), 0)
        self.assertEqual(bridge.seats(0)[1:], bridge.seats(-1)[1:])


if __name__ == "__main__":
    unittest.main()
