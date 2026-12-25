"""Independent objectives, not ordinal progress or unspent resources."""

import json
import unittest
from fractions import Fraction as F
from itertools import product
from unittest.mock import patch

from strength import volunteer_choices as view
from strength.adventure import grid_policy
from strength.adventure import outcome_shares as goals
from strength.adventure import stages_report as report
from strength.adventure.captive_report import data


class Shares(unittest.TestCase):
    def test_independent(self):
        rule = report.CURRENT
        for n in range(4):
            subjects = {k: j < n for j, k in enumerate(rule.targets)}
            for delivered in (True, False):
                leaf = rule.leaf("checked", subjects, delivered)
                q = F(n + 9 * int(delivered), 12)
                self.assertEqual(
                    (leaf.low, leaf.high, leaf.rank_eligible), (q, q, False)
                )
                self.assertEqual(goals.tally(1, n, int(delivered), 3, 25), q * 300)
        self.assertEqual(goals.legacy(1, 0, 1, 0, 3, 25), 300)
        self.assertEqual(goals.tally(1, 0, 1, 3, 25), 225)

    def test_bounds(self):
        rule = report.CURRENT
        verdict = dict(zip(rule.targets, (None, True, False), strict=True))
        self.assertEqual(rule.read(verdict, None), (F(1, 12), F(11, 12)))
        self.assertEqual(rule.read(verdict, True), (F(10, 12), F(11, 12)))
        with self.assertRaises(ValueError):
            rule.read({}, True)
        with self.assertRaises(ValueError):
            rule.read(verdict, 1)
        with self.assertRaises(ValueError):
            goals.OutcomeRule(("same", "same"), F(1, 4))
        with self.assertRaises(ValueError):
            goals.OutcomeRule(("map",), 0.25)
        with self.assertRaises(ValueError):
            goals.legacy(2, 4, 1, 0, 3, 25)
        with self.assertRaises(ValueError):
            goals.tally(1, 1, 2, 3, 25)
        with self.assertRaises(ValueError):
            rule.bounds(2, 2, None)

    def test_linked(self):
        # Physical delivery presupposes pickup. Receiving it is never a second 100%.
        rule = goals.OutcomeRule(("fragment",), F(1, 4), linked=True)
        self.assertEqual(rule.read({"fragment": True}, False), (F(1, 4),) * 2)
        self.assertEqual(rule.read({"fragment": True}, True), (1, 1))
        self.assertEqual(rule.read({"fragment": False}, None), (0, 0))
        for missing in (None, False):
            with self.assertRaises(ValueError):
                rule.read({"fragment": missing}, True)
        for pct in range(101):
            self.assertEqual(
                goals.tally(5, 4, 2, 1, pct, linked=True),
                goals.legacy(5, 4, 2, 2, 1, pct),
            )
        with self.assertRaises(ValueError):
            goals.tally(1, 0, 1, 1, 25, linked=True)

    def test_distance(self):
        self.assertEqual(report.measurement(), {"primary": "square", "quarantined": {}})
        audit = report.check_landing

        def bad(mode, key, points):
            if mode == "square":
                raise grid_policy.RangeConflict("blocked")
            audit(mode, key, points)

        with patch.object(report, "check_landing", bad):
            self.assertEqual(report.measurement()["primary"], "alternating")
        with (
            patch.object(
                report, "check_landing", side_effect=grid_policy.RangeConflict("both")
            ),
            self.assertRaises(grid_policy.RangeConflict),
        ):
            report.measurement()
        with (
            patch.object(report, "check_landing", side_effect=ValueError("missing")),
            self.assertRaisesRegex(ValueError, "missing"),
        ):
            report.measurement()


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = data(report.OUTPUT / "groups.csv")
        cls.handoffs = data(report.OUTPUT / "witness.csv")

    def test_reconstruct(self):
        self.assertEqual(report.verify()["primary"], "square")
        self.assertFalse(
            json.loads((report.OUTPUT / "evidence.json").read_bytes())["rankEligible"]
        )
        self.assertEqual(len(self.rows), 984)
        self.assertEqual(len(self.handoffs), 1733)
        self.assertEqual(len(view.payload()["stages"]), 984)
        self.assertEqual(view.PAGE.read_bytes(), view.render())

    def test_checkpoint(self):
        for grid, arm in product(report.play.MODES, report.ARMS):
            w = [q for q in self.handoffs if q["arm"] == arm and q["grid"] == grid]
            self.assertTrue(w)
            rows = [
                x
                for x in self.rows
                if x["batch"] == "all" and x["grid"] == grid and x["arm"] == arm
            ]
            self.assertEqual(sum(int(x["finish"]) for x in rows), len(w))
            for x in rows:
                self.assertEqual(int(x["n"]), 572)
                self.assertLessEqual(int(x["low300"]), int(x["delta300"]))
                self.assertGreaterEqual(int(x["high300"]), int(x["delta300"]))
                self.assertEqual(
                    int(x["change300"]),
                    (-75 if arm == "missed" else 0) * int(x["finish"]),
                )
            if arm == "missed":
                self.assertEqual(len(w), 54 if grid == "square" else 51)
                self.assertTrue(
                    all(
                        t["roadDead"] == "7"
                        and t["other"]
                        and int(t["Nor"]) > 0
                        and t["fellLater"] == "0"
                        for t in w
                    )
                )
            elif arm == "defend":
                lost = [t for t in w if t["fellLater"] == "7"]
                self.assertEqual(len(lost), 2 if grid == "square" else 7)
                self.assertTrue(
                    all(
                        t["rescued"] == "7" and t["roadDead"] == "0" and t["other"]
                        for t in lost
                    )
                )
                if grid == "square":
                    self.assertEqual({t["seed"] for t in lost}, {"3620570254"})

    def test_common_start(self):
        self.assertEqual(len(data(report.OUTPUT / "paired.csv")), 336)
        for x in data(report.OUTPUT / "sensitivity.csv"):
            self.assertEqual(int(x["comparisons"]), 780)
            if x["arm"] == "missed" and x["share"] != "100":
                self.assertEqual(int(x["tiesChanged"]) + int(x["vsOverride"]), 0)
        for g in report.play.MODES:
            rows = [x for x in self.rows if x["grid"] == g and x["batch"] == "all"]

            def part(arm, rows=rows):
                return [x for x in rows if x["arm"] == arm]

            self.assertEqual(
                sum(int(x["tower"]) for x in part("defend")), 1 if g == "square" else 2
            )
            for a, b in zip(part("stand"), part("defend"), strict=True):
                for k in ("first", "losses", "unresolved", "index", "n"):
                    self.assertEqual(a[k], b[k])

    def test_every_arrival_and_not_only_wins(self):
        movements = data(report.OUTPUT / "trade.csv")
        self.assertEqual(len(movements), 246)
        for mode, arrive, extra, saved, won, lost in (
            ("square", 7395, 7551, 128, 323, 67),
            ("alternating", 7924, 7891, 145, 424, 73),
        ):
            rows = [x for x in movements if x["grid"] == mode and x["batch"] == "all"]
            self.assertEqual(
                [
                    sum(int(x[k]) for x in rows)
                    for k in ("meetings", "additional", "spared", "gained", "lost")
                ],
                [arrive, extra, saved, won, lost],
            )
            for r in rows:
                self.assertEqual(
                    int(r["retained"]),
                    int(r["earned"]) + int(r["spared"]) - int(r["additional"]),
                )
        for r in self.rows:
            if int(r["index"]) == 0:
                self.assertEqual(
                    tuple(
                        int(r[k])
                        for k in ("delta300", "keepDelta300", "low300", "high300")
                    ),
                    (0,) * 4,
                )
            self.assertEqual(
                int(r["keep300"]), int(r["score300"]) - 25 * int(r["laterLoss"])
            )
        records = data(report.OUTPUT / "checkpoint.csv")
        self.assertEqual(
            {int(r["everyBatch"]) for r in records if r["share"] == "25"}, {17}
        )
