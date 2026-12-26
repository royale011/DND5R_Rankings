"""The signal affects legal future actions, never an attack already rolled."""

import json
import unittest
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory

from strength import mouth_view
from strength.adventure import grid_policy
from strength.adventure import junction_revisit as junction
from strength.adventure import mouth_chase as chase
from strength.adventure import mouth_proof as proof
from strength.adventure import mouth_report as report
from strength.adventure.chapter_trials import save
from strength.adventure.replay_csv import csv_bytes


class Authority(unittest.TestCase):
    def test_decisions_are_private(self):
        v = {
            "clash": True,
            "message": "back",
            "afterOrder": True,
            "expired": False,
            "visibleDown": False,
            "seenReturn": False,
        }
        self.assertEqual(proof.reply(v, "listen"), "lower")
        self.assertEqual(proof.reply(v, "noise"), "up")
        self.assertEqual(proof.reply(v | {"visibleDown": True}, "listen"), "check")
        self.assertEqual(proof.reply(v | {"message": None}, "listen"), "look")
        self.assertEqual(proof.reply(v | {"afterOrder": False}, "noise"), "lower")
        self.assertEqual(proof.reply(v | {"message": "help"}, "listen"), "up")

    def test_do_not_borrow_cunning_action(self):
        q = {
            "start": [
                {"stage": "shaft", "depth": v, "id": str(v)} for v in [5, 10, 15]
            ],
            "base": 30,
            "rise": 0,
            "from": 0,
            "atRisk": True,
            "canDash": True,
            "seat": 3,
            "id": "rogue",
        }
        self.assertEqual(proof.clear(q, "listen", 2), (25, True))
        with self.assertRaises(ValueError):
            proof.clear(q, "listen", 1)
        self.assertEqual(proof.clear(q | {"canDash": False}, "listen", 1), (0, False))
        self.assertEqual(proof.clear(q, "tight", 2), (0, False))

    def test_first_unused_turn_and_previous_turn_share_a_second(self):
        h = {
            "sequence": {"ids": [2, 17, 0, 1, 3, 18, 19, 16], "r": 2},
            "rd": 2,
            "ord": 1,
            "phase": "turn",
            "clock": 106,
        }
        self.assertEqual(chase.shift(h, 17, 100), (106, 1))
        self.assertEqual(chase.shift(h, 2, 100), (112, 0))
        self.assertEqual(chase.shift(h, 0, 100), (107, 2))
        self.assertEqual(
            chase.shift(
                h | {"ord": -1, "rd": 3, "clock": 112, "phase": "round"}, 2, 100
            ),
            (112, 0),
        )
        with self.assertRaises(ValueError):
            chase.shift(h, 20, 100)

    def test_no_serial_penalty_or_free_recovery(self):
        h = {
            "sequence": {"ids": [2, 17, 0, 1], "r": 2},
            "rd": 2,
            "ord": 0,
            "phase": "turn",
            "clock": 106,
        }
        shaft = {
            "order": [
                {"id": name, "reached": False, "depth": height, "due": None}
                for name, height in [("wizard", 10), ("warlock", 25)]
            ]
        }
        trace = [
            {"type": "back-foot", "id": t["id"], "reason": "continue"}
            for t in shaft["order"]
        ]
        self.assertEqual(chase.earliest(shaft, trace, h, 100), (109, 2))
        trace[1]["reason"] = "slow"
        self.assertEqual(chase.earliest(shaft, trace, h, 100), (706, 0))
        trace[1]["reason"] = "ongoing"
        shaft["order"][1]["due"] = 526
        self.assertEqual(chase.earliest(shaft, trace, h, 100), (526, 0))

    def test_fallback_covers_whole_day(self):
        ok = {"primary": "square", "quarantined": {}}
        fault = {"primary": "alternating", "quarantined": {"square": ["inconsistent"]}}
        self.assertEqual(
            report.primary("square", {"movement": ok, "pressure": ok}), "square"
        )
        self.assertEqual(
            report.primary("square", {"movement": ok, "pressure": fault}), "alternating"
        )
        self.assertEqual(
            report.primary("alternating", {"movement": ok, "pressure": ok}),
            "alternating",
        )
        with self.assertRaises(grid_policy.RangeConflict):
            report.primary(
                "square",
                {
                    "movement": fault,
                    "pressure": {
                        "primary": "square",
                        "quarantined": {"alternating": ["bad"]},
                    },
                },
            )
        with self.assertRaises(ValueError):
            report.primary(
                "square",
                {
                    "movement": ok,
                    "pressure": {"primary": "alternating", "quarantined": {}},
                },
            )

    def test_approach_checks_each_diagonal(self):
        start = (21, 13)
        floor = frozenset((x, y) for x in range(19, 22) for y in range(11, 14))
        for g, fee in (("square", 10), ("alternating", 15)):
            cost, path = chase.approach(floor, start, g)
            self.assertEqual(cost, fee)
            chase.audit(g, 0, (start, cost, path, floor, 10))
            with self.assertRaises(grid_policy.RangeConflict):
                chase.audit(g, 0, (start, cost + 5, path, floor, 10))
        self.assertIsNone(
            chase.approach(frozenset({start, (20, 12), (19, 11)}), start, "square")
        )


class Matching(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h = report.verified()
        cls.table = report.rows("totals")
        cls.cases = report.rows("records")

    def test_reconstruct_from_public_inputs(self):
        outputs = report.rebuild(
            self.cases, report.rows("decisions"), report.rows("positions")
        )
        with TemporaryDirectory() as d:
            for k, rows in outputs.items():
                name, _, _ = save(Path(d), k, rows, compress=k in report.LARGE)
                self.assertEqual(
                    csv_bytes(Path(d) / name), csv_bytes(report.PUBLIC / name), k
                )

    def test_conditional_leaves_do_not_inflate_population(self):
        self.assertFalse(self.h["rankEligible"] or self.h["scoresWritten"])
        self.assertEqual(len(self.cases), 4329)
        self.assertEqual(len(report.rows("decisions")), 122)
        for t in self.table:
            x = {
                k: F(t[k])
                for k in (
                    "n",
                    "cargo",
                    "hostage",
                    "selfSafe",
                    "othersSafe",
                    "safe",
                    "unknown",
                    "dead",
                    "average",
                    "back",
                    "afterClash",
                    "afterHit",
                    "quick",
                    "newOrder",
                    "readyAfter",
                    "newlyFree",
                )
            }
            expected = 512 if t["batch"] in ("main", "retry") else 128
            self.assertEqual(x["n"], expected if t["part"] == "all" else expected // 2)
            self.assertEqual(x["average"] * x["n"], 75 * x["cargo"] + 25 * x["hostage"])
            self.assertEqual(x["safe"] + x["dead"] + x["unknown"], 4 * x["n"])
            self.assertEqual(x["safe"], x["selfSafe"] + x["othersSafe"])
            self.assertTrue(
                x["afterHit"] <= x["afterClash"] <= x["back"]
                and x["quick"] <= x["newOrder"]
                and x["readyAfter"] <= x["newlyFree"]
            )

    def test_actual_decisions_and_corrections(self):
        scenes = mouth_view.examples(report.PUBLIC)
        self.assertEqual(scenes["227122060|listen"]["life"], "VVVV")
        self.assertEqual(scenes["227122060|noise"]["life"], "?D??")
        self.assertEqual(scenes["227122057|correct"]["hostage"], "1")
        self.assertEqual(scenes["227122057|listen"]["hostage"], "0")
        rows = report.rows("messages")
        quick = {
            (v["group"], v["leaf"], v["mode"]) for v in self.cases if int(v["quick"])
        }
        for t in rows:
            k = t["group"], t["leaf"], t["mode"]
            if k not in quick:
                continue
            z = json.loads(t["trace"])
            j = next(
                i for i, e in enumerate(z) if e["type"] == "word" and e["revision"]
            )
            self.assertEqual(
                (z[j - 1]["kind"], z[j]["word"], z[j + 1]["type"]),
                ("slow", "help", "heard"),
            )
            self.assertEqual(proof.where(z[j - 1]), proof.where(z[j]))
            quick.remove(k)
        self.assertFalse(quick)

    def test_signed_goods_and_conditional_pursuit(self):
        for t in report.rows("pursuit"):
            self.assertLessEqual(F(t["fast"]), F(t["parallel"]))
            self.assertLessEqual(F(t["parallel"]), F(t["slow"]))
            self.assertLessEqual(F(t["cargoLive"]), F(t["laterCargo"]))
            self.assertLessEqual(F(t["prior"]) + F(t["laterCargo"]), F(t["n"]))

    def test_view_stays_in_sync(self):
        self.assertEqual(mouth_view.render(), mouth_view.PAGE.read_bytes())


class Junction(unittest.TestCase):
    def test_stopping_in_town_changes_the_clock(self):
        h = 3600
        at, via = junction.timing(44 * h, 44 * h, 48 * h)
        self.assertEqual((72 * h - at, 72 * h - via), (74400, -12000))
        with self.assertRaises(ValueError):
            junction.timing(44 * h, 44 * h, 46 * h)

    def test_only_completed_rests_are_counted(self):
        self.assertFalse(junction.verified()["rankEligible"])
        rows = junction.captive_report.data(junction.PUBLIC / "routes.csv.gz")
        self.assertEqual(len(rows), 975)
        for r in rows:
            if int(r["window"]):
                self.assertEqual(
                    (r["prior"], r["restHere"], r["capable"]), ("1", "1", "4")
                )
                self.assertGreater(int(r["directLeft"]), 0)
        with TemporaryDirectory() as tmp:
            for k, table in (
                ("clock", junction.totals(rows)),
                ("sensitivity", junction.effect(rows)),
            ):
                name, _, _ = save(Path(tmp), k, table)
                self.assertEqual(
                    csv_bytes(Path(tmp) / name), csv_bytes(junction.PUBLIC / name), k
                )
        z = next(
            t
            for t in junction.effect(rows)
            if t["level"] == "2"
            and t["grid"] == "square"
            and t["mode"] == "listen"
            and t["other"] == "noise"
        )
        self.assertEqual((z["sharedfull"], z["sharedref"]), (3, 8))
        self.assertEqual((z["minus"], z["plus"]), (F(175, 2048), F(1475, 2048)))
