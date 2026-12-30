"""Agreed return, real care, one extra visit, and separate reporting."""

import csv
import unittest
from copy import deepcopy

from strength.adventure import grid_policy as grid
from strength.adventure import shuttle_check as audit
from strength.adventure import shuttle_report as report


def table(name):
    with (report.PUBLIC / (name + ".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


class Return(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {}
        series = report.day.archive.restore(report.PUBLIC)
        for block in (
            "main-square",
            "cue-square",
            "check-square-hold",
            "check-square-signal",
        ):
            for r in series[block]:
                if r["seed"] in (12104021, 12104025, 89251158, 120211120, 143812915):
                    cls.rows[r["seed"], r.get("cue", r["shuttle"])["plan"]] = r

    def sample(self, plan="signal", seed=12104025):
        return deepcopy(self.rows[seed, plan]), self.rows[seed, "hold"]

    def test_reconstruct_every_ledger(self):
        meta = report.verify()
        self.assertFalse(meta["rankEligible"])
        self.assertEqual(meta["grid"], {"primary": "square", "quarantined": {}})
        self.assertEqual(
            meta["counts"],
            {"main": 1156, "cue": 132, "check": 1120, "order": 768, "policy": 228},
        )
        self.assertEqual(meta["draws"]["episodes"], 3404)
        self.assertEqual(meta["triggered"], dict.fromkeys(grid.MODES, 38))
        self.assertEqual(meta["openings"], dict.fromkeys(grid.MODES, 1024))

    def test_two_volunteers_no_automatic_permission(self):
        r, old = self.sample()
        for k in ("episode", "to", "caster", "who"):
            forged = deepcopy(r)
            forged["shuttle"]["permits"][1][k] = None
            with self.assertRaises(ValueError):
                audit.starting(forged, old, "square")
        r["gestures"].pop()
        with self.assertRaises(ValueError):
            audit.starting(r, old, "square")

    def test_earlier_death_unknown_to_dispatch(self):
        for seed in (12104021, 143812915):
            r, old = self.sample(seed=seed)
            self.assertTrue(audit.signal_point(old)[3])
            self.assertEqual(len(r["shuttle"]["landings"]), 1)
            self.assertTrue(r["shuttle"]["launch"])
            self.assertTrue(report.day.terms(old))

    def test_person_landed_then_died(self):
        r, old = self.sample(seed=120211120)
        x = report.facts(r, old)
        self.assertEqual(
            [x[k] for k in ("secondBrought", "secondSafe", "secondDead")], [1, 0, 1]
        )
        r["shuttle"]["landings"][1]["end"][1] = False
        with self.assertRaises(ValueError):
            audit.check_clock(r, "square")

    def test_no_extra_reaction_or_refund(self):
        r, _ = self.sample()
        visits = audit.check_clock(r, "square")
        r["cue"]["released"]["react"] = True
        with self.assertRaises(ValueError):
            audit.check_plan(r, visits)
        r, _ = self.sample("silence")
        self.assertEqual(len(audit.jumps(r)), 2)
        self.assertEqual(r["slots"][0][5][4], 1)
        r["slots"][0][5][4] += 1
        with self.assertRaises(ValueError):
            audit.travel(r, "square")

    def test_must_still_have_guard_and_focus(self):
        for key in ("guardPresent", "focused", "react"):
            r, _ = self.sample()
            r["cue"]["signal"][key] = False
            with self.assertRaises(ValueError):
                audit.check_plan(r, audit.check_clock(r, "square"))

    def test_handoff_and_expedition(self):
        r, base = self.sample("secure")
        move = next(
            x for x in r["shuttle"]["proof"] if x[2] == "give" and x[4] == "main"
        )
        move[4] = "free"
        with self.assertRaises(ValueError):
            audit.check_clock(r, "square")
        r, _ = self.sample("secure")
        self.assertTrue(r["vane"])
        r["road"][0][2] -= 1
        with self.assertRaises(ValueError):
            audit.cargo(r, base)

    def test_care_and_enemy_response(self):
        normal, base = self.sample(seed=89251158)
        pressure, _ = self.sample("hostile", 89251158)
        self.assertTrue(report.facts(normal, base)["secondSafe"])
        self.assertTrue(report.facts(pressure, base)["wizardDead"])
        pressure["cue"]["plan"] = "signal"
        with self.assertRaises(ValueError):
            audit.check_room(
                pressure,
                base,
                audit.signal_point(base)[0],
                audit.check_clock(pressure, "square"),
                "square",
            )
        r, _ = self.sample()
        e = next(z for z in r["shuttle"]["dock"] if z["kind"] == "medicine")
        e["face"] = 1 + e["face"] % 20
        with self.assertRaises(ValueError):
            audit.check_clock(r, "square")

    def test_complete_order_required_and_wraps(self):
        r, _ = self.sample()
        seq = audit.turns(r)
        for i in range(len(seq)):
            self.assertEqual(report.policy(seq[i:] + seq[:i], True), "signal")
        self.assertEqual(report.policy(seq, False), "hold")
        self.assertEqual(report.policy(seq[:-1], True), "hold")
        seq.remove(audit.DRAGON)
        seq.insert(seq.index(audit.W), audit.DRAGON)
        self.assertEqual(report.policy(seq, True), "hold")

    def test_disclosure_cannot_use_hidden_state_or_post_hoc_success(self):
        _, base = self.sample()
        self.assertIsNone(report.notice(base, False)["view"])
        self.assertEqual(report.notice(base, True)["choice"], "signal")
        old = deepcopy(base)
        i = audit.signal_point(old)[0]
        old["battle"]["combat"]["tape"] = old["battle"]["combat"]["tape"][: i + 1]
        old.pop("stopEvidence")
        old.pop("vane")
        self.assertEqual(report.notice(old, True), report.notice(base, True))
        self.assertEqual(report.notice(old, False)["choice"], "hold")
        self.assertTrue(
            all(type(x) is str for x in report.notice(old, True)["view"]["sequence"])
        )

    def test_both_grids_and_no_resampling(self):
        rows = table("guard")
        for m in grid.MODES:
            groups = {}
            for row in rows:
                if row["grid"] == m:
                    groups.setdefault((row["seed"], row["plan"]), []).extend(
                        range(int(row["firstDie"]), int(row["lastDie"]) + 1)
                    )
            self.assertEqual(len(groups), 76)
            self.assertTrue(
                all(sorted(v) == list(range(1, 21)) for v in groups.values())
            )
        self.assertEqual(
            sum(
                v["subset"] == "same"
                and v["plan"] == "signal"
                and v["grid"] == "square"
                for v in table("paired")
            ),
            11,
        )

    def test_aggregate_counts_whole_outcomes_only(self):
        s = {
            (r["panel"], r["plan"]): r
            for r in table("summary")
            if r["grid"] == "square" and r["window"] == "all"
        }
        for plan, expected in (
            ("hold", (0, 0, 0, 12, 53)),
            ("secure", (2, 12, 3, 12, 40)),
            ("signal", (8, 8, 10, 12, 53)),
            ("open-signal", (5, 0, 6, 12, 58)),
            ("open-hostile", (4, 1, 5, 12, 56)),
        ):
            self.assertEqual(
                tuple(
                    int(s["original", plan][k])
                    for k in (
                        "secondSafe",
                        "wizardDead",
                        "usedBoth",
                        "installed",
                        "safe",
                    )
                ),
                expected,
            )
        v = next(
            r
            for r in table("openings")
            if r["panel"] == "new512" and r["plan"] == "open-signal"
        )
        self.assertEqual(
            [
                int(v[k])
                for k in ("returning", "safeDelta", "deathDelta", "installed", "fifths")
            ],
            [3, 2, 0, 77, 6],
        )

    def test_only_a_real_geometry_conflict_triggers_the_fallback(self):
        r, _ = self.sample()
        r["shuttle"]["landings"][0]["point"] = [400, 470, 0]
        with self.assertRaises(grid.RangeConflict):
            audit.check_clock(r, "square")
        r, _ = self.sample()
        r["shuttle"]["proof"].clear()
        with self.assertRaises(ValueError) as failure:
            audit.check_clock(r, "square")
        self.assertNotIsInstance(failure.exception, grid.RangeConflict)
