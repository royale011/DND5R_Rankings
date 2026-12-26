"""The party may have assistance even when nobody else is able to take a turn."""

import unittest

from strength.adventure import rescue_cutoff as closure
from strength.adventure import rescue_trade as preview
from strength.adventure import steed_account as rescue
from strength.adventure.captive_report import data


class SurvivingOptions(unittest.TestCase):
    def test_grounded_mount_must_have_a_round_trip(self):
        model = rescue.play
        for mode in ("square", "alternating"):
            corner = model.REAR
            target = (corner[0], corner[1] + 5)
            offered = model.path(mode, target, frozenset([target]))
            self.assertIsNotNone(offered)
            trajectory, cost, phase = offered
            self.assertEqual(trajectory, trajectory[::-1])
            self.assertEqual(
                (cost, phase),
                model.cells.travel(mode, trajectory, 2, floor=model.trail.TRACK),
            )
            self.assertLessEqual(cost, 60)
            self.assertIsNone(model.path(mode, target, frozenset([target, corner])))
            self.assertIsNone(
                model.path(mode, (target[0], target[1] + 10), frozenset())
            )
        with self.assertRaises(ValueError):
            rescue.control(
                "square",
                1,
                "first",
                [None, [[2, 1, 0, 0, 1, 1, [0, 64], 1]], None, 0, 0],
            )

    def test_the_replacement_can_have_a_paladin_too(self):
        self.assertEqual(rescue.verify(), 42768)
        a = data(rescue.PUBLIC / "road.csv")
        rows = [
            r
            for r in a
            if r["preference"] == "allies"
            and r["arm"] == "first"
            and r["grid"] == "square"
            and r["batch"] == "all"
        ]
        self.assertEqual(len(rows), 41)
        refs = {int(r["index"]): r for r in rows}
        self.assertEqual(
            [int(refs[0][k]) for k in ("before", "first", "netGain")], [162, 169, 0]
        )
        self.assertEqual(
            [
                int(refs[8][k])
                for k in ("before", "first", "netGain", "paired", "pairedDiff")
            ],
            [608, 658, 43, 518, 40],
        )
        self.assertEqual(sum(int(q["plus"]) for q in rows), 606)
        self.assertEqual(sum(int(q["minus"]) for q in rows), 144)
        self.assertTrue(all(r["rankEligible"] == "False" for r in a))

    def test_end_of_action_is_a_sensitivity_test(self):
        self.assertEqual(closure.verify(), 246)
        for row in data(closure.PUBLIC / "subjects.csv"):
            seq = [int(row[v]) for v in closure.SCOPES]
            self.assertEqual(seq, sorted(seq, reverse=True))
            self.assertEqual(seq[-1], int(row["low"]))
            self.assertEqual(row["rankEligible"], "False")
        rows = data(closure.PUBLIC / "comparison.csv")
        self.assertEqual(
            {
                r["arm"]: int(r["ordered"])
                for r in rows
                if r["grid"] == "square" and r["batch"] == "all"
            },
            {
                "all": 0,
                "laterExcluded": 0,
                "retainSteeds": 40,
                "noActions": 144,
                "noActionsOrReturns": 780,
            },
        )

    def test_attempts_are_not_handpicked_victories(self):
        self.assertEqual(preview.generate(), 756)
        cells = data(preview.PUBLIC / "choices.csv")
        check = next(
            r
            for r in cells
            if r["grid"] == "square"
            and r["rule"] == "once"
            and r["batch"] == "all"
            and r["index"] == "-1"
        )
        self.assertEqual(
            [
                int(check[k])
                for k in ("launch", "early", "completed", "loss", "other", "add")
            ],
            [556, 342, 111, 98, 445, 52],
        )
        for r in cells:
            self.assertEqual(int(r["completed"]) + int(r["other"]), int(r["launch"]))
            if r["index"] == "0":
                self.assertEqual(int(r["extraNet"]), 0)
