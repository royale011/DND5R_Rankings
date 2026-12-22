"""The active timeline and the information available before a decision must agree."""

import unittest
from copy import deepcopy
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory

from strength import niche_view
from strength.adventure import grid_policy
from strength.adventure import niche_proof as gate
from strength.adventure import niche_report as report
from strength.adventure import niche_second as second
from strength.adventure import niche_watch as patrol
from strength.adventure import rim_signal as calls
from strength.adventure.chapter_trials import save
from strength.adventure.replay_csv import csv_bytes


class Decisions(unittest.TestCase):
    def test_stop_after_a_useful_report(self):
        party = [{"fit": True, "aid": False} for _ in range(3)]
        view = {"members": party, "growl": True, "seen": []}
        self.assertTrue(gate.decide(view, "regular"))
        self.assertFalse(second.selected(view))
        silent = view | {"growl": False}
        self.assertTrue(second.selected(silent))
        self.assertFalse(gate.decide(silent, "regular"))
        spotted = silent | {"seen": [{"waiting": True}]}
        self.assertTrue(gate.decide(spotted, "regular"))
        self.assertFalse(gate.decide(spotted, "press"))
        self.assertEqual(second.signature(spotted), silent)
        self.assertTrue(
            second.selected(silent | {"seen": [{"waiting": True}], "secret": 99})
        )
        party[-1]["aid"] = True
        self.assertFalse(second.selected(silent))

    def test_blocked_corners_do_not_open_a_view(self):
        p = (0, 0)
        q = (2, 2)
        floor = {p, (1, 1), q}
        self.assertFalse(gate.sight(floor, p, q))
        self.assertTrue(gate.sight(floor | {(0, 1), (2, 1)}, p, q))
        self.assertTrue(gate.sight(floor | {(0, 1), (2, 1)}, q, p))
        self.assertFalse(gate.sight({p, (2, 0)}, p, (2, 0)))
        self.assertEqual(gate.length("square", p, q), 10)
        self.assertEqual(gate.length("alternating", p, q), 15)

    def test_physical_investigator(self):
        floor = {(x, y) for x in range(19, 25) for y in range(11, 16)}
        x = {
            "speed": 40,
            "used": 20,
            "path": [[23, 14], [22, 14], [21, 13], [20, 12], [20, 11]],
        }
        patrol.path("square", floor, x, ["Ripper", "Klarg"])
        with self.assertRaises(grid_policy.RangeConflict):
            patrol.path("alternating", floor, x, ["Ripper", "Klarg"])
        patrol.path("alternating", floor, x | {"used": 25}, ["Ripper", "Klarg"])
        with self.assertRaises(grid_policy.RangeConflict):
            patrol.path("square", floor - {(21, 13)}, x, ["Ripper"])

    def test_fallback_is_whole_or_quarantined(self):
        data = {
            k: {
                "blocks": {"n": []},
                "geometry": {"n": {"primary": "square", "quarantined": {}}},
            }
            for k in report.STAGES
        }
        prior = {"primary": "square"}
        self.assertEqual(report.ruler(data, prior), "square")
        row = data["roles"]["geometry"]["n"]
        row.update(primary="alternating", quarantined={"square": ["bad movement"]})
        self.assertEqual(report.ruler(data, prior), "alternating")
        row["quarantined"]["alternating"] = ["conflict"]
        with self.assertRaises(grid_policy.RangeConflict):
            report.ruler(data, prior)


class Matched(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = report.verified()
        cls.totals = report.rows("totals")

    def find(
        self, arm, scope="whole", side="full", level="2", grid="square", part="all"
    ):
        return next(
            t
            for t in self.totals
            if (t["plan"], t["scope"], t["side"], t["level"], t["grid"], t["part"])
            == (arm, scope, side, level, grid, part)
        )

    def test_regenerate_all_matched_scores(self):
        x = report.rebuild(
            *(report.rows(k) for k in ("cases", "receipts", "actives", "interrupted"))
        )
        self.assertEqual(len(x["starts"]), 62464)
        with TemporaryDirectory() as work:
            for k, v in x.items():
                name = save(Path(work), k, v, compress=k in report.LARGE)[0]
                self.assertEqual(
                    csv_bytes(report.PUBLIC / name), csv_bytes(Path(work) / name), k
                )

    def test_no_earlier_vision_or_turn_credit(self):
        self.assertFalse(self.meta["rankEligible"] or self.meta["scoresWritten"])
        for x in self.totals:
            self.assertEqual(F(x["score"]), 75 * F(x["cargo"]) + 25 * F(x["hostage"]))
            self.assertEqual(
                F(x["safe"]) + F(x["dead"]) + F(x["unknown"]), 4 * F(x["n"])
            )
            if x["plan"].endswith("listen-first"):
                self.assertLessEqual(F(x["detected"]) + F(x["seen"]), F(x["close"]))
                self.assertEqual(F(x["forced"]), 0)
            if x["plan"].endswith("listen-regular") or x["plan"] == "blind-regular":
                self.assertEqual(F(x["seen"]), 0)
        self.assertEqual(
            {F(x["n"]) for x in self.totals if x["scope"] == "conditions"}, {64, 128}
        )

    def test_discovery_and_actual_outcomes(self):
        m = self.find("listen-first")
        self.assertEqual(
            [F(m[k]) for k in ("n", "close", "detected", "seen", "withdraw")],
            [512, F(147, 4), 27, F(23, 4), F(91, 4)],
        )
        ref = self.find("listen-first", side="ref")
        a = self.find("first")
        b = self.find("first", side="ref")
        self.assertLess(F(m["average"]), F(a["average"]))
        self.assertGreater(
            F(m["average"]) - F(ref["average"]), F(a["average"]) - F(b["average"])
        )
        self.assertEqual(F(self.find("lead/embers-regular", "conditions")["seen"]), 42)
        x = next(
            v
            for v in report.rows("order")
            if all(
                v[k] == s
                for k, s in {
                    "study": "base",
                    "level": "2",
                    "grid": "square",
                    "side": "full",
                    "trigger": "selective",
                }.items()
            )
        )
        self.assertEqual(
            [
                F(x[k])
                for k in ("n", "first", "earlierAttack", "priorHarm", "down", "emerged")
            ],
            [27, 4, 22, F(25, 2), F(11, 2), F(25, 2)],
        )

    def test_one_source_one_trial(self):
        rows = report.rows("interrupted")
        with self.assertRaises(ValueError):
            report.watch.group([rows[0], deepcopy(rows[0])])
        keys = {(x["group"], x["leaf"]) for x in report.rows("sequence")}
        self.assertEqual(len(keys), 537)
        self.assertEqual(len(report.rows("actives")), 454)

    def test_presence_and_payment(self):
        roster = report.rows("roster")
        self.assertEqual(len(roster), 16)
        self.assertFalse(any(int(x["offers"]) for x in roster))
        tests = {(v["level"], v["role"]): v for v in report.rows("materials")}
        for level in ("1", "2"):
            self.assertEqual(tests[level, "bad-value"]["available"], "0")
            self.assertEqual(tests[level, "ritual"]["elapsed"], "4200")
            self.assertEqual(tests[level, "ritual"]["used"], "1")
        self.assertEqual(tests["1", "hour"]["slotCost"], "1")
        self.assertEqual(tests["2", "hour"]["available"], "0")

    def test_relay_totals_and_coverage(self):
        calls.verified()
        records = report.captive_report.data(calls.PUBLIC / "records.csv")
        self.assertEqual(len(records), 98)
        for row in records:
            self.assertLessEqual(F(row["onTime"]), F(row["alerted"]))
            self.assertLessEqual(F(row["alerted"]), F(row["inRange"]))
            if int(row["danger"]):
                self.assertEqual(row["screened_score"], row["quiet_score"])
            else:
                self.assertEqual(row["screened_score"], row["whisper_score"])
        with TemporaryDirectory() as d:
            save(Path(d), "totals", calls.totals(records))
            self.assertEqual(
                (Path(d) / "totals.csv").read_bytes(),
                (calls.PUBLIC / "totals.csv").read_bytes(),
            )

    def test_no_missing_view_filters(self):
        model = niche_view.model()
        for scope, toggles in (
            ("whole", ("", "more/")),
            ("conditions", ("", "lead/", "wolf/", "wolf/lead/")),
        ):
            for prefix in toggles:
                for mode in (
                    "first",
                    "listen-regular",
                    "embers-regular",
                    "listen-first",
                ):
                    arm = (
                        "more"
                        if (prefix, mode) == ("more/", "first")
                        else prefix + mode
                    )
                    self.assertEqual(
                        len(
                            [
                                k
                                for k in model["rows"]
                                if k.startswith(scope + "|") and k.endswith("|" + arm)
                            ]
                        ),
                        24,
                    )
        for t in model["examples"]:
            if t["found"]:
                self.assertFalse(t["seen"])
        self.assertEqual(niche_view.render(), niche_view.PAGE.read_bytes())


if __name__ == "__main__":
    unittest.main()
