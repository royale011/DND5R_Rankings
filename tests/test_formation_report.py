"""Check individual receipts, not just the final raw counts of three probes."""

import json
import unittest
from collections import Counter

from strength.adventure import formation_metrics as metrics
from strength.adventure import formation_report as report
from strength.adventure.captive_report import data


class Probe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.receipts = data(report.PUBLIC / report.FILES[0])
        cls.docs = [json.loads(row["record"]) for row in cls.receipts]
        cls.gates, cls.roads, cls.rites = [
            data(report.PUBLIC / name) for name in report.FILES[1:]
        ]

    def test_rebuild(self):
        h = report.verify()
        self.assertFalse(h["rankEligible"])
        self.assertEqual([row[1] for row in h["tables"]], [645, 768, 125, 672])
        with self.assertRaises(ValueError):
            report.rebuild([self.receipts[1]] + self.receipts[1:], h["programs"])

    def test_group_does_not_move_rolls(self):
        for site in ("1E", "3A", "3E"):
            v = next(
                k
                for k in self.docs
                if k["q"]["site"] == site and "old" in k.get("rows", {})
            )
            self.assertEqual(
                v["rows"]["copy"]["evidence"], v["rows"]["old"]["evidence"]
            )
            ledger = v["rows"]["post"]["order"]
            for a, b in zip(ledger, v["rows"]["single"]["order"], strict=True):
                self.assertEqual(a["draws"], b["draws"])
                self.assertLess(len({m[3] for m in a["rolls"]}), len(a["rolls"]))
            wrong = json.loads(json.dumps(ledger))
            wrong[0]["draws"][0][2] ^= 1
            with self.assertRaises(ValueError):
                metrics.check_order(v["q"], "post", wrong)

    def test_heal_before_turning_the_corner(self):
        for tag, esc, casualties in (
            ("post", 98, 58),
            ("look", 99, 57),
            ("again", 100, 55),
        ):
            sample = [
                x for x in self.gates if x["phase"] == "extra" and x["arm"] == tag
            ]
            self.assertEqual(len(sample), 128)
            self.assertEqual(sum(int(x["escaped"]) for x in sample), esc)
            self.assertEqual(sum(int(x["deaths"]) for x in sample), casualties)
        choice = next(
            x["records"]["look"]
            for x in self.docs
            if x.get("records", {}).get("look", {}).get("decision")
        )
        with self.assertRaisesRegex(ValueError, "unfunded"):
            metrics.gate(choice | {"receipts": []})

    def test_paid_ritual_and_simultaneous_admissions(self):
        for condition, a, b in (
            ("immediate", 32, 32),
            ("open", 24, 32),
            ("middle", 8, 24),
            ("late", 0, 8),
            ("restart", 32, 32),
        ):
            sample = [
                x
                for x in self.rites
                if x["window"] == condition and x["arm"] == "clock"
            ]
            self.assertEqual(len(sample), 32)
            self.assertEqual(
                [sum(int(r[k]) for r in sample) for k in ("before", "safe", "tie")],
                [a, b, b - a],
            )
        case = next(
            v["rows"]["clock"]["evidence"]
            for v in self.docs
            if v["q"]["window"] == "immediate"
        )
        with self.assertRaises(ValueError):
            metrics.rite(case | {"attested": case["attested"][1:]})

    def test_march_never_reads_the_second_route_before_it_opens(self):
        observations = {}
        for record, doc in zip(self.receipts, self.docs, strict=True):
            if record["folder"] != "march":
                continue
            q, s = doc["q"], doc["summary"]
            self.assertFalse(s["gaps"])
            key = (q.get("map", "front"), q["seed"])
            observations.setdefault(key, {})[q["window"]] = doc["prefix"], s["orders"]
            if not s["receipt"]:
                self.assertTrue(s["actors"][0][2])
                self.assertEqual(s["changes"], [])
                self.assertEqual(s["at"], 14430)
                self.assertEqual(s["callers"][2], ["warlock", False, True])
        self.assertEqual(len(observations), 24)
        for v in observations.values():
            self.assertEqual(v["default"], v["split"])
        rows = [x for x in self.roads if x["phase"] == "march"]
        for plan, halted, maps in (("front", 0, 8), ("rotate", 4, 7), ("posts", 8, 6)):
            here = [x for x in rows if x["assignment"] == plan]
            self.assertEqual(
                sum(int(x["both"]) for x in here if x["window"] == "split"), halted
            )
            self.assertEqual(
                sum(int(x["receipt"]) for x in here if x["window"] == "default"), maps
            )

    def test_road_information_and_receipt(self):
        sample = [x for x in self.roads if x["phase"] == "march"]
        self.assertEqual(
            Counter((x["window"], x["assignment"]) for x in sample),
            {
                (a, b): 8
                for a in ("default", "split")
                for b in ("front", "posts", "rotate")
            },
        )
        for x in sample:
            if x["assignment"] == "front":
                self.assertEqual(x["reassigned"], "0")
            if x["assignment"] == "posts":
                self.assertEqual(x["reassigned"], "2")
            if x["receipt"] == "1":
                self.assertTrue(x["received"])
        old = next(
            a["summary"]
            for a in self.docs
            if a["q"]["site"] == "3A" and a.get("summary", {}).get("receipt")
        )
        with self.assertRaises(ValueError):
            metrics.road(old | {"changes": []})
        with self.assertRaises(ValueError):
            metrics.road(
                old
                | {
                    "orders": [
                        {
                            "reason": "first stopped",
                            "at": 4530,
                            "signal": [],
                            "known": [],
                        }
                    ]
                }
            )
