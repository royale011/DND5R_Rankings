"""Paired timing, source visibility, repeat budget and street geometry."""

import json
import unittest
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory

from strength import aid_choices
from strength.adventure import care_request_report as r
from strength.adventure import grid_policy
from strength.adventure import long_road_report as road
from strength.adventure import triboar_proof as shapes
from strength.adventure.chapter_trials import save
from strength.adventure.replay_csv import csv_bytes


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = r.verified()
        cls.den = r.rows("visits")
        cls.late = r.rows("revisit")
        cls.street = r.rows("streetCases")
        cls.falls = r.rows("falls")

    def test_no_selection_from_hidden_stock(self):
        for key in ("lateLog", "firstLog"):
            groups = {}
            for record in r.rows(key):
                seen = json.loads(record["events"])
                discussion = seen["support"]
                if not discussion:
                    continue
                request = discussion[0]
                self.assertEqual(request["type"], "care-intent")
                self.assertIsNone(request["request"]["knownAid"])
                self.assertEqual(request["query"], "care")
                token = record["leaf"], record["visit"], record["copy"]
                self.assertEqual(groups.setdefault(token, request), request)
                chain = seen["custody"]
                self.assertLessEqual(len(chain), 2)
                if chain:
                    self.assertEqual(chain[0][1]["fromHolder"], "Yeemik")
                    self.assertGreater(chain[0][0], request["time"])
                    if len(chain) == 2:
                        self.assertEqual(
                            chain[0][1]["toHolder"], chain[1][1]["fromHolder"]
                        )
                        self.assertIsNone(chain[1][1]["toHolder"])

    def test_real_conditions_and_controls(self):
        self.assertFalse(self.data["rankEligible"] or self.data["scoresWritten"])
        self.assertEqual(
            sum(v["reason"] == "spent" for v in self.den if v["trial"] == "same"), 781
        )
        self.assertEqual(len(self.late), 992)
        for v in self.late:
            if v["reason"] == "unchanged":
                self.assertEqual(v["ask"], "0")
            if v["trial"] in ("shown", "decline", "here"):
                self.assertEqual((v["issued"], v["committed"]), ("0", "0"))
            self.assertEqual(int(v["dead"]) + int(v["unknown"]) + int(v["safe"]), 4)
        for v in self.den + self.late:
            self.assertLessEqual(int(v["issued"]), int(v["permission"]))
            self.assertLessEqual(int(v["permission"]), int(v["ask"]))
            self.assertEqual(
                int(v["fed"]), sum(int(v[z]) for z in ("lost", "ready", "noTurn"))
            )
            self.assertEqual(
                int(v["score"]), 75 * int(v["cargo"]) + 25 * int(v["hostage"])
            )

    def test_who_can_really_act(self):
        carrying = [v for v in self.den if v["trial"] == "carry"]
        self.assertEqual(
            [
                sum(int(t[k]) for t in carrying)
                for k in ("issued", "used", "fed", "ready", "acted")
            ],
            [868, 210, 157, 117, 115],
        )
        self.assertEqual(
            sum(int(t["interrupted"]) for t in self.den if t["trial"] == "slow"), 3
        )
        self.assertTrue(
            all(int(t["used"]) == 0 for t in self.den if t["trial"] == "keep")
        )
        quiet = [
            v for v in self.late if v["trial"] == "carry" and v["visit"] == "quiet"
        ]
        self.assertEqual(
            [
                sum(int(v[k]) for v in quiet)
                for k in ("issued", "committed", "used", "ready", "hostage")
            ],
            [30, 29, 9, 6, 1],
        )

    def test_stop_is_a_separate_action(self):
        self.assertEqual(len(self.falls), 1460)
        messages = [v for t in self.falls for v in json.loads(t["history"])]
        self.assertTrue(
            any(
                t["before"] == 10
                and t["temp"] == 2
                and t["raw"] == 4
                and t["after"] == 8
                for t in messages
            )
        )
        self.assertTrue(any(t["feather"] and t["amount"] == 0 for t in messages))
        for t in self.falls:
            if t["changed"] == "1":
                self.assertGreater(int(t["hp"]), 3)
                self.assertLessEqual(int(t["hp"]), int(t["limit"]))
        for v in r.rows("totals"):
            self.assertEqual(F(v["n"]), 512 if v["part"] == "all" else 256)
            self.assertEqual(
                F(v["average"]) * F(v["n"]), 75 * F(v["cargo"]) + 25 * F(v["hostage"])
            )

    def test_rebuild_reports(self):
        data = r.rebuild(self.den, self.late, self.falls, self.street)
        with TemporaryDirectory() as d:
            for k, rows in data.items():
                f, _, _ = save(Path(d), k, rows, compress=k in r.BULK)
                self.assertEqual(csv_bytes(r.PUBLIC / f), csv_bytes(Path(d) / f), k)

    def test_half_covered_and_cube(self):
        self.assertTrue(shapes.circle(17.5, 7.5))
        self.assertFalse(shapes.circle(17.5, 12.5))
        point = {"width": 15, "xy": [20, 15], "z": 0}
        self.assertTrue(shapes.covers({"kind": "fire", "centre": [2.5, 2.5]}, point))
        with self.assertRaises(grid_policy.RangeConflict):
            shapes.covers(
                {"kind": "fire", "centre": [2.5, 2.5]}, point | {"xy": [21, 15]}
            )
        for t in self.street:
            self.assertEqual(
                sum(int(t[k]) for k in ("kept", "escaped", "stillOpen")), 1
            )
            self.assertEqual(sum(int(t[k]) for k in ("safe", "dead", "unknown")), 4)
            if t["trial"] == "still":
                self.assertEqual(t["shakes"], "0")
            if t["trial"] == "fire":
                self.assertEqual(t["affected"], "0")
            if t["trial"] == "same":
                self.assertEqual(t["cast"], "0")

    def test_ruler_is_not_chosen_by_net(self):
        q = self.data["rulers"]
        self.assertEqual(r.decide(["square", "square"], q), "square")
        for k in q:
            a = q | {
                k: {"primary": "alternating", "quarantined": {"square": ["conflict"]}}
            }
            self.assertEqual(r.decide(["square", "square"], a), "alternating")
            with self.assertRaises(grid_policy.RangeConflict):
                r.decide(
                    ["square", "square"],
                    q
                    | {
                        k: {
                            "primary": "square",
                            "quarantined": {"alternating": ["bad"]},
                        }
                    },
                )

    def test_resident_arrival_and_death(self):
        h = road.verify()
        self.assertFalse(h["rankEligible"])
        table = r.captive_report.data(road.PUBLIC / "town.csv")
        self.assertEqual(
            r.captive_report.data(road.PUBLIC / "totals.csv"),
            [{k: str(v) for k, v in x.items()} for x in road.group(table)],
        )
        for t in table:
            self.assertLessEqual(int(t["afterDeath"]), int(t["alive"]))
            self.assertLessEqual(int(t["residentAlive"]) + int(t["residentDeaths"]), 8)

    def test_preview(self):
        self.assertEqual(aid_choices.PAGE.read_bytes(), aid_choices.render())
        model = aid_choices.model()
        self.assertTrue(all("cast" in v for v in model["town"].values()))
