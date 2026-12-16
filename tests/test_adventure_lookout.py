"""Checks for the distinction between a sighting, an action, and a timely warning."""

import csv
import unittest
from copy import deepcopy

from strength.adventure import grid_policy as grid
from strength.adventure import lookout_clock as clock
from strength.adventure import lookout_report as report
from strength.adventure.dens_grid import TRACK


def rows(key, **tags):
    with (report.PUBLIC / (key + ".csv")).open(encoding="utf-8-sig") as source:
        return [
            r
            for r in csv.DictReader(source)
            if all(r[k] == str(v) for k, v in tags.items())
        ]


def count(sample, field):
    return sum(int(x[field]) for x in sample)


class Lookout(unittest.TestCase):
    def test_recreate_all_actions_and_outcomes(self):
        info = report.verify()
        self.assertEqual(info["records"], 3075)
        self.assertEqual(info["grid"], {"primary": "square", "quarantined": {}})
        self.assertEqual(info["matched"], 12544)
        self.assertFalse(info["rankEligible"])

    def test_gate_and_darkness_are_symmetric(self):
        origin = clock.GUARDS[clock.EYES]
        self.assertFalse(clock.sees(origin, 50))
        self.assertTrue(clock.sees(origin, 51))
        self.assertTrue(clock.sees(origin, 67))
        self.assertFalse(clock.sees(origin, 68))
        self.assertFalse(clock.sees(origin, 69))
        self.assertTrue(clock.sees(TRACK[66], 69))
        self.assertTrue(clock.sees(TRACK[65], 69))
        self.assertEqual(
            [x for x, p in clock.GUARDS.items() if clock.sees(p, 67)], [clock.EYES]
        )

    def test_friendly_blocker_does_not_spend_the_second_turn(self):
        for m, end in (("square", 65), ("alternating", 64)):
            positions = deepcopy(clock.GUARDS)
            first = clock.follow(m, positions, clock.EYES, 67, True)
            self.assertEqual(first["feet"], 30)
            old = deepcopy(positions)
            self.assertIsNone(clock.follow(m, old, clock.MAGE, 67, False))
            next_move = clock.follow(m, positions, clock.MAGE, 67, True)
            self.assertLessEqual(next_move["feet"], 30)
            self.assertEqual(next_move["cells"][-1], TRACK[end])
            self.assertNotEqual(positions[clock.EYES], positions[clock.MAGE])
        self.assertEqual(len(rows("cases", selected=0)), 35)
        self.assertEqual(len(rows("cases", study="reach", selected=1)), 35)

    def test_no_free_magic_action(self):
        sample = rows("windows", study="holdout", grid="square", which=1, side="inner")
        self.assertEqual(len(sample), 7)
        self.assertEqual(count(sample, "searched"), 7)
        self.assertEqual(sum(v["reason"] == "visible-aura" for v in sample), 2)
        single = next(v for v in sample if v["seed"] == "346412051")
        self.assertEqual(
            (single["mageDistance"], single["mageAction"], single["reason"]),
            ("20", "cast", ""),
        )
        for v in rows("windows", selected=1, reason="visible-aura"):
            self.assertEqual(v["mageAction"], "aura")
            self.assertLessEqual(int(v["mageDistance"]), 30)
        self.assertFalse(any(v["reason"] == "repeat" for v in rows("windows", which=1)))

    def test_one_alarm_radius_and_no_telepathic_message(self):
        p = TRACK[66]
        noisy = clock.sound("square", 316412009, "shout", p)
        soft = clock.sound("square", 316412009, "voice", p)
        none = clock.sound("square", 316412009, "local", p)
        self.assertEqual(noisy["ds"], soft["ds"])
        self.assertEqual(noisy["radius"], 5 * soft["radius"])
        self.assertTrue(
            all(x[3] == (x[2] <= noisy["radius"]) for x in noisy["listeners"])
        )
        self.assertFalse(any(x[3] for x in none["listeners"]))
        for label, n, dist in [
            ("usual", 3, 6),
            ("search", 16, 2),
            ("local-search", 16, 6),
        ]:
            group = rows("cases", arm=label, selected=1, grid="square", exposure=51)
            group = [v for v in group if v["study"] != "holdout"]
            self.assertEqual(
                (len(group), count(group, "reaction"), count(group, "installed")),
                (16, n, dist),
            )
            self.assertEqual(count(group, "vault"), 0)
            if label == "local-search":
                self.assertEqual(count(group, "cave"), 0)

    def test_declarations_do_not_pick_best_exit(self):
        for m, direct, pause in [
            ("square", [1, 1, 7, 10, 7, 11, 18], [1, 1, 7, 10, 7, 11, 19]),
            ("alternating", [1, 1, 6, 11, 8, 14, 20], [1, 1, 6, 11, 8, 14, 20]),
        ]:
            for arm, target in (("usual", direct), ("pace", pause)):
                group = rows("policies", grid=m, arm=arm)
                self.assertEqual([int(t["installed"]) for t in group], target)
                for t in group:
                    self.assertEqual((t["n"], t["reference"]), ("64", "1"))
                    self.assertEqual(int(t["change"]), int(t["gain"]) - int(t["loss"]))
        self.assertEqual(
            len(
                rows("paired", grid="square", arm="usual", seat="Druid", plan="survey")
            ),
            64,
        )
        self.assertTrue(
            {x["seed"] for x in rows("cases", study="holdout")}.isdisjoint(
                {x["seed"] for x in rows("paired")}
            )
        )

    def test_order_counts_are_conditional(self):
        sample = clock.initiative_table()
        self.assertEqual(len(sample), 20)
        self.assertEqual(
            tuple(
                sum(x[k] for x in sample)
                for k in ("possibilities", "ongoing", "fresh", "tiedGuards")
            ),
            (8000, 4120, 3240, 240),
        )
        for seed in (316412009, 326412017, 336412034):
            cycle = clock.order(seed)
            self.assertEqual(set(cycle["ring"]), set(clock.GUARDS))
            self.assertEqual(len(cycle["ring"]), 7)

    def test_incomplete_evidence_is_not_a_geometry_fallback(self):
        fields, ids, pool = report.ledger.old.parse(report.PUBLIC, "reach")
        with self.assertRaises(ValueError):
            next(report.ledger.unpack("reach", fields, ids[1:], pool))
        cases = {m: {1: True, 2: True} for m in grid.MODES}

        def anomaly(m, k, _):
            grid.consistent(m != "square" or k != 2, "inconsistent extension")

        self.assertEqual(grid.choose(cases, anomaly)["primary"], "alternating")
        with self.assertRaises(grid.RangeConflict):
            grid.choose(
                cases, lambda m, k, r: grid.consistent(k != 2, "bad on both boards")
            )
