"""Verify the paid 1A arrival, decision comparisons and ordinary-seat checks."""

import unittest
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory

from strength import scout_view
from strength.adventure import grid_policy
from strength.adventure import reference_paths as paths
from strength.adventure import scout_report as report
from strength.adventure import scout_timing as timing
from strength.adventure import scout_verify as audit
from strength.adventure.chapter_trials import save
from strength.adventure.replay_csv import csv_bytes


class ScoutGate(unittest.TestCase):
    def test_changed_chance(self):
        who = {"mail": False, "id": "rogue", "stealth": 7}
        sample = {
            "phase": "out",
            "faces": [1],
            "total": 8,
            "seen": True,
            "watch": [
                {"id": i, "raw": d, "alert": d >= 9, "mod": -1}
                for i, d in zip(audit.WATCH, (6, 15, 4), strict=True)
            ],
        }
        self.assertTrue(audit.roll_check(249122058, who, sample, False))
        for player, back in ((who, True), (who | {"mail": True}, False)):
            with self.assertRaises(ValueError):
                audit.roll_check(249122058, player, sample, back)

    def test_opportunity_does_not_undo_exposure(self):
        a = (None, None, {"event": "outbound", "readyThree": 1})
        self.assertIs(timing.early(a, None), a)
        b = (None, None, {"event": "inbound", "readyThree": 1})
        with self.assertRaises(ValueError):
            timing.early(b, (None, None, {"event": "immediate", "disengage": 1}))

    def test_geometry_not_a_vote_on_score(self):
        samples = {mode: {1: 0, 2: 1} for mode in grid_policy.MODES}

        def check(mode, k, x):
            grid_policy.consistent(
                mode == "alternating" or k != 1, "paid step mismatch"
            )

        self.assertEqual(grid_policy.choose(samples, check)["primary"], "alternating")
        with self.assertRaises(grid_policy.RangeConflict):
            grid_policy.choose(
                samples, lambda m, k, x: grid_policy.consistent(False, "broken")
            )

    def test_thirteen_dice_are_not_inherited(self):
        returners = list(paths.check_pool())
        for name in ("watch", "relay", "profile"):
            rows = [(r["spent"], r["gained"]) for r in returners if r["arm"] == name]
            self.assertEqual(len(rows), 96)
            self.assertEqual(
                rows,
                [(r["spent"], r["gained"]) for r in returners if r["arm"] == "watch"],
            )
        self.assertTrue(
            all(t["spent"] == 0 for t in returners if t["arm"] == "reserve")
        )
        self.assertTrue(
            all(
                0 < t["spent"] <= 52
                for t in returners
                if t["gap"] and t["arm"] != "reserve"
            )
        )


class ActualDay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = report.verified()
        cls.leaves = report.rows("leaves")

    def test_triggered_branches_only(self):
        self.assertFalse(self.meta["rankEligible"] or self.meta["scoresWritten"])
        self.assertEqual(self.meta["primary"], "square")
        self.assertTrue(
            all(not g["quarantined"] for g in self.meta["geometry"].values())
        )
        self.assertEqual(len({r["receipt"] for r in self.leaves}), len(self.leaves))
        touched = set()
        changed = set()
        for r in self.leaves:
            key = (r["level"], r["seed"], r["grid"], r["side"], r["loss"], r["method"])
            if int(r["corrected"]):
                changed.add(key)
                self.assertFalse(int(r["reverse"]))
            if int(r["reverse"]):
                touched.add(key)
            if r["loss"]:
                self.assertFalse(int(r["cargo"]))
            if r["shared"]:
                self.assertEqual(r["event"], "unseen")
                self.assertEqual(r["members"], "3")
                self.assertGreaterEqual(int(r["contactAt"]), int(r["shared"]) + 6060)
                if r["denAt"]:
                    self.assertTrue(int(r["arrived"]))
            if r["event"] == "inbound":
                self.assertTrue(r["back"])
            if r["event"] == "outbound":
                self.assertFalse(r["back"])
        self.assertTrue(touched)
        self.assertEqual(changed, touched)

    def test_denominator_and_cost(self):
        for z in report.rows("summary"):
            n = int(z["n"])
            self.assertEqual(F(z["net"]), F(z["full"]) - F(z["ref"]))
            self.assertEqual(F(z["net"]), F(z["cargoPart"]) + F(z["guidePart"]))
            self.assertTrue(F(z["low"]) <= F(z["net"]) <= F(z["high"]))
            for side in ("full", "ref"):
                self.assertEqual(
                    sum(F(z[side + "_" + k]) for k in ("village", "dead", "unknown")),
                    4 * n,
                )
                self.assertEqual(
                    F(z[side + "_village"]),
                    F(z[side + "_selfSafe"]) + F(z[side + "_othersSafe"]),
                )
        days = report.rows("days")
        self.assertEqual(sum(int(t["starts"]) for t in days), 6656)
        self.assertTrue(
            all(t["eligible"] == t["paid"] and int(t["missing"]) == 0 for t in days)
        )
        self.assertEqual(sum(int(t["paid"]) for t in days), 168)
        self.assertEqual(sum(int(t["spent"]) for t in days), 713)
        for z in report.rows("recovery"):
            self.assertEqual(int(z["level"]), int(z["reserve"]))
            self.assertGreater(int(z["afterHP"]), int(z["baselineHP"]))
            self.assertEqual(
                int(z["level"]) - int(z["remaining"]), len(z["first"].split("/"))
            )
        self.assertEqual(len(report.rows("spot")), 16)

    def test_rebuild(self):
        data = report.table.compare(self.leaves)
        data.update(bank=list(paths.audit_bank()), pools=list(paths.check_pool()))
        with TemporaryDirectory() as d:
            for k, items in data.items():
                filename, _, _ = save(Path(d), k, items, compress=k in report.LARGE)
                self.assertEqual(
                    csv_bytes(Path(d) / filename),
                    csv_bytes(report.PUBLIC / filename),
                    k,
                )
        self.assertEqual(scout_view.render(), scout_view.PAGE.read_bytes())

    def test_layout_stays_separate(self):
        counts = Counter(
            (x["policy"], x["grid"], x["level"]) for x in report.rows("paired")
        )
        for (policy, _, _), n in counts.items():
            self.assertEqual(n, 64 if policy in report.table.SAMPLE else 512)
        self.assertEqual(
            len(counts), 4 * (len(report.table.SAMPLE) + len(report.table.PROTOCOL))
        )


if __name__ == "__main__":
    unittest.main()
