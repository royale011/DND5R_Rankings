"""Regression for witnessed events, continuing decisions and unchanged parent weights."""

import json
import unittest
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory

from strength import den_reentry_view as page
from strength.adventure import den_reentry_report as evidence
from strength.adventure import den_reentry_tables as tables
from strength.adventure import grid_policy
from strength.adventure.chapter_trials import save
from strength.adventure.replay_csv import csv_bytes


class Reentry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = evidence.verified()
        cls.records = evidence.rows("records")
        cls.short = evidence.rows("smallerRoutes")
        cls.totals = evidence.rows("totals")

    def test_permanent_eligibility_and_fallback(self):
        self.assertFalse(self.meta["scoresWritten"] or self.meta["rankEligible"])
        stages = list(self.meta["proof"])
        ok = {"primary": "square", "quarantined": {}}
        bad = {"primary": "alternating", "quarantined": {"square": ["wrong length"]}}
        q = {k: ok for k in stages}
        self.assertEqual(evidence.ruler("square", q), "square")
        self.assertEqual(evidence.ruler("alternating", q), "alternating")
        for name in stages:
            self.assertEqual(evidence.ruler("square", q | {name: bad}), "alternating")
            with self.assertRaises(grid_policy.RangeConflict):
                evidence.ruler(
                    "square",
                    q
                    | {
                        name: {
                            "primary": "alternating",
                            "quarantined": {"alternating": ["bad"]},
                        }
                    },
                )
            with self.assertRaises(ValueError):
                evidence.ruler(
                    "square", q | {name: {"primary": "alternating", "quarantined": {}}}
                )

    def test_rebuild_all_public_calculations(self):
        with TemporaryDirectory() as d:
            for k, data in tables.outputs(self.records, self.short).items():
                fn, _, _ = save(Path(d), k, data, compress=k in evidence.BULK)
                self.assertEqual(
                    csv_bytes(Path(d) / fn), csv_bytes(evidence.PUBLIC / fn), k
                )

    def test_conditional_actions_never_inflate_the_cohort(self):
        with self.assertRaises(ValueError):
            tables.lookup(self.records[:-1])
        with self.assertRaises(ValueError):
            tables.lookup(self.records + self.records[:1])
        for r in self.totals:
            n = 512 if r["part"] == "all" else 256
            self.assertEqual(int(r["n"]), n)
            self.assertEqual(
                F(r["after"]) * n, 75 * F(r["cargo"]) + 25 * F(r["hostage"])
            )
            self.assertEqual(F(r["dcargo"]), 0)
            self.assertEqual(sum(F(r[z]) for z in ("dsafe", "ddead", "dunknown")), 0)
            self.assertEqual(F(r["dselfSafe"]) + F(r["dothersSafe"]), F(r["dsafe"]))

    def test_earlier_receipt_outlasts_a_return(self):
        for t in self.records + self.short:
            self.assertEqual(t["cargo"], "1")
            self.assertLessEqual(int(t["cut"]), 259200)
            path = [
                int(t[k])
                for k in (
                    "hostage",
                    "released",
                    "ransom",
                    "presented",
                    "evidence",
                    "killed",
                )
            ]
            self.assertEqual(path, sorted(path))
            self.assertEqual(int(t["dead"]), t["life"].count("D"))
            self.assertEqual(int(t["safe"]), t["life"].count("V"))
            self.assertEqual(int(t["unknown"]), t["life"].count("?"))
            self.assertNotEqual(t["end"], "repeat-west-open")

    def test_only_real_witnesses_can_report(self):
        for a in ("confirm", "tell", "relay"):
            group = [
                t
                for t in self.records
                if t["mode"] == "listen" and t["trial"] == a and t["copy"] == "1"
            ]
            self.assertEqual(len(group), 62)
            self.assertEqual(sum(int(t["seen"]) for t in group), 62)
            self.assertEqual(
                sum(int(t["guard"]) for t in group), 61 if a == "relay" else 0
            )
            for t in group:
                self.assertEqual(
                    t["report"],
                    "visitor"
                    if a == "tell"
                    else "eyewitness"
                    if a == "relay" and t["eye"] == "1"
                    else "none",
                )
                self.assertEqual(t["assent"], "continue")

    def test_casualty_known_at_last_meeting(self):
        decisions = evidence.rows("decision")
        for c in decisions:
            self.assertEqual(c["saved"], "VDVV")
            self.assertEqual(c["met"], c["trigger"])
            if c["met"] == "1":
                d = json.loads(c["receipt"])["choice"]
                self.assertEqual(c["assent"], d["terms"])
                self.assertEqual(len(d["initial"]), 4)
                self.assertFalse(d["healer"] or d["recovery"])
                self.assertTrue(d["unsupported"])
        for trial in ("quiet", "volunteer", "told", "ask", "prove"):
            group = [t for t in self.short if t["trial"] == trial]
            self.assertEqual(sum(t["departed"] == "3" for t in group), 14 * 8)
            self.assertEqual(sum(t["departed"] == "4" for t in group), 4 * 8)
            for t in group:
                if t["met"] == "1":
                    self.assertEqual(int(t["missing"]), int(t["departed"]) - 3)
        positive = [
            v
            for v in decisions
            if v["trial"] == "volunteer" and v["assent"] == "continue"
        ]
        self.assertEqual(len(positive), 9)
        self.assertEqual(sum(v["life"].count("D") - 1 for v in positive), 7)

    def test_only_effective_rescues_count(self):
        a = [
            v
            for v in self.records
            if v["mode"] == "listen"
            and v["trial"] == "confirm"
            and v["level"] == "2"
            and v["grid"] == "square"
        ]
        self.assertEqual(len(a), 168)
        self.assertEqual(sum(int(v["killed"]) for v in a), 52)
        self.assertEqual(sum(int(v["hostage"]) for v in a), 42)
        for v in evidence.rows("care"):
            self.assertNotEqual(v["previous"], v["current"])
            detail = json.loads(v["events"])
            rec = next(
                t["cover"] for t in detail["actions"] if t["type"] == "west-care"
            )
            self.assertLess(rec["clearAt"], rec["awake"])
            self.assertLess(rec["awake"], rec["rejoined"])

    def test_real_assignment_of_fresh_dice(self):
        stamp = {}
        for t in self.records:
            key = t["seed"], t["copy"]
            self.assertEqual(t["secondSeed"], stamp.setdefault(key, t["secondSeed"]))
            self.assertNotEqual(t["secondSeed"], t["seed"])
        self.assertEqual(len(stamp), len(set(stamp.values())))

    def test_offline_page(self):
        self.assertEqual(page.render(), page.PAGE.read_bytes())
