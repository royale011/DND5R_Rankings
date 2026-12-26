"""Replay the exposure decisions and reconcile the saved aggregates without a live runner."""

import unittest
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory

from strength import slot_view
from strength.adventure import grid_policy
from strength.adventure import slot_evidence as evidence
from strength.adventure import slot_excavation as site
from strength.adventure import slot_order as order
from strength.adventure import slot_report as report
from strength.adventure.chapter_trials import save
from strength.adventure.replay_csv import csv_bytes


class Conditions(unittest.TestCase):
    def test_cost_before_exception(self):
        known = {
            "first": 2,
            "cantrip": True,
            "isCarrier": False,
            "bloodied": False,
            "wounded": 1,
            "fallen": 0,
        }
        self.assertEqual(evidence.reason("last", known), "ordinary")
        self.assertEqual(evidence.reason("two", known), "conserve")
        self.assertEqual(evidence.reason("protect", known), "conserve")
        self.assertEqual(evidence.reason("press", known), "pressure")
        known.update(kind="Fume Drake", adjacent=1, warning=None)
        self.assertEqual(evidence.reason("witness", known), "pressure")
        known.update(warning={"at": 5})
        self.assertEqual(evidence.reason("witness", known), "conserve")
        self.assertEqual(
            evidence.reason("witness", known | {"kind": "Fire Snake"}), "pressure"
        )

    def test_shield_needs_preparation_trigger_and_slot(self):
        q = {"day": "2A"}
        before = ["wizard", "Wizard", 7, False, False, 0, 0, [4, 3, 2] + [0] * 6]
        after = before[:-1] + [[3, 3, 2] + [0] * 6]

        def try_pay(face, available=True):
            ward = {
                "id": "wizard",
                "at": 1,
                "turn": 18,
                "roll": face,
                "bonus": 5,
                "ac": 15,
                "rank": 1,
                "before": before[-1],
                "after": after[-1],
            }
            value = {
                "begin": {
                    "team": [before],
                    "prepared": [["Shield"] if available else []],
                },
                "end": [after],
                "budget": {"choices": [], "payments": [ward]},
                "paid": [[1, 18, [["wizard", "Shield", 1]]]],
            }
            return evidence.verify_cost(q, "two", value)

        self.assertEqual(try_pay(10)[("Shield", 1)], 1)
        for roll in (1, 9, 15, 20):
            with self.assertRaises(ValueError):
                try_pay(roll)
        with self.assertRaises(ValueError):
            try_pay(12, False)

    def test_excavation_requires_a_reachable_work_area(self):
        for mode in grid_policy.MODES:
            self.assertEqual(site.distance(mode, [-5, 20]), 10)
            self.assertEqual(site.distance(mode, [-5, 15]), 5)
            row = {
                "budget": {
                    "excavation": [
                        {
                            "id": "giant",
                            "round": 3,
                            "kind": "dig",
                            "point": [-5, 20],
                            "distance": 5,
                            "work": 0,
                        }
                    ]
                },
                "fragment": "buried",
            }
            with self.assertRaises(grid_policy.RangeConflict):
                site.verify(mode, row)
        self.assertNotEqual(
            site.distance("square", [60, 60]), site.distance("alternating", [60, 60])
        )

    def test_next_opportunity_wraps_but_does_not_wait_for_health(self):
        q = {
            "lineup": [16, 2, 1, 0, 3],
            "canRespond": [
                {
                    "name": "Shortbow",
                    "range": 15,
                    "limit": 80,
                    "free": True,
                    "heal": False,
                    "cost": True,
                    "seat": 3,
                }
            ],
            "ready": [3],
        }
        self.assertFalse(order.check({"forecast": q}))
        q["canRespond"][0]["heal"] = True
        with self.assertRaises(ValueError):
            order.check({"forecast": q})
        q["ready"] = []
        self.assertTrue(order.check({"forecast": q}))


class Results(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = report.verified()

    def test_ledger(self):
        self.assertEqual(self.meta["primary"], "square")
        self.assertFalse(
            self.meta["retired"]["included"]
            or self.meta["rankEligible"]
            or self.meta["scoresWritten"]
        )
        self.assertTrue(
            all(not r["quarantined"] for r in self.meta["1A"]["geometry"].values())
        )
        self.assertEqual(self.meta["1B"]["geometry"]["primary"], "continuous")
        self.assertEqual(self.meta["2A"]["geometry"]["primary"], "square")

    def test_offline_rebuild(self):
        inputs = {
            k: report.rows(k)
            for k in report.LARGE - {"1A-paired", "1B-paired", "2A-paired"}
            | {"2A-upper"}
        }
        output = report.rebuild(inputs)
        self.assertEqual(set(output) | set(inputs) | {"2A-dig"}, report.SHEETS)
        with TemporaryDirectory() as folder:
            for k, items in output.items():
                name, _, _ = save(Path(folder), k, items, compress=k in report.LARGE)
                self.assertEqual(
                    csv_bytes(Path(folder) / name),
                    csv_bytes(report.PUBLIC / name),
                    k,
                )

    def test_shadow_policies_do_not_read_results(self):
        for t in report.rows("1B-records"):
            if t["key"] == "reference":
                self.assertEqual((t["shields"], t["missiles"]), ("0", "0"))
            if t["key"] == "translation":
                self.assertEqual(t["missiles"], "0")
            if t["planTest"] == "bare":
                self.assertEqual(t["shields"], "0")
            self.assertLessEqual(int(t["gift"]), int(t["cleared"]))
        for v in report.rows("2A-upper"):
            self.assertLessEqual(
                int(v["upcast"]), {"regular": 0, "first": 1, "both": 2}[v["strategy"]]
            )
            self.assertEqual(int(v["safe"]) + int(v["dead"]) + int(v["unknown"]), 4)
            self.assertLessEqual(int(v["escaped"]) + int(v["kept"]), 1)
        for row in report.rows("1A-summary"):
            self.assertEqual(
                sum(F(row[k]) for k in ("safe", "dead", "unknown")), 4 * int(row["n"])
            )
            if row["arm"] == "ordered":
                self.assertEqual(
                    F(row["windows"]) - F(row["waitAlly"]), F(row["guard"])
                )

    def test_receipt_sample(self):
        counts = Counter((x["grid"], x["seat"]) for x in report.rows("2A-dig"))
        self.assertEqual(list(counts.values()), [48] * 4)
        self.assertEqual(len(report.rows("witness")), 716)
        self.assertEqual(sum(int(t["changed"]) for t in report.rows("witness")), 498)
        self.assertEqual(
            sum(
                int(t["n"])
                for t in report.rows("seconds")
                if t["part"] == t["kind"] == "all"
            ),
            len(report.rows("pulse")),
        )
        self.assertEqual(slot_view.render(), slot_view.PAGE.read_bytes())


if __name__ == "__main__":
    unittest.main()
