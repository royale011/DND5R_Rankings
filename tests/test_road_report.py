"""Verify each published handoff with the original clocks and caster payments."""

import json
import unittest
from collections import Counter
from copy import deepcopy
from itertools import product

from strength import steading_choices
from strength.adventure import road_audit as audit
from strength.adventure import road_report as proof
from strength.adventure.captive_report import data


class Steading(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = data(proof.PUBLIC / "receipts.csv.gz")
        cls.docs = [(r["name"], json.loads(r["payload"])) for r in cls.records]
        cls.rows = data(proof.PUBLIC / "cases.csv")

    def sample(self, label):
        return [r for k, r in self.docs if k == label]

    def test_no_invented_deployment_or_released_score(self):
        h = proof.verify()
        self.assertFalse(h["rankEligible"])
        self.assertEqual(len(self.docs), 277)
        with self.assertRaises(ValueError):
            proof.restore(self.records[1:], h["programs"])
        control = next(x for x in self.sample("roads") if x["spec"]["case"] == "silent")
        with self.assertRaises(ValueError):
            audit.camp(control | {"moves": [{"id": "rogue", "at": 3630}]})
        self.assertEqual(
            Counter(x["spec"]["case"] for x in self.sample("roads")),
            {"unknown": 16, "briefed": 32, "language": 4, "silent": 4, "map": 8},
        )

    def test_observation_and_contact(self):
        for d in self.sample("search"):
            msg = d["legs"]["meeting"]
            self.assertFalse(msg[0]["wizardVisible"])
            self.assertLessEqual(
                next(e["distance"] for e in msg if e["action"] == "describe-fall"), 30
            )
            bad = deepcopy(msg)
            next(e for e in bad if e["action"] == "inspect companion")["from"] = [
                600,
                -900,
                0,
            ]
            with self.assertRaises(ValueError):
                audit.local_exchange(bad, "warlock")
            if d["spec"]["latch"] == "loud":
                self.assertIsNone(d["report"]["receipt"])
                self.assertTrue(d["report"]["gaps"])
                self.assertEqual(sum(a["action"] == "guard-awakened" for a in msg), 2)

    def test_forbidden_search_and_honest_retry(self):
        checked = [
            r
            for r in self.rows
            if r["phase"] == "limited" and r["terrain"] == "surface"
        ]
        self.assertEqual(
            (len(checked), sum(int(r["delivered"]) for r in checked)), (48, 14)
        )
        self.assertTrue(
            all(r["wallTries"] == "1" and r["wizardDead"] == "0" for r in checked)
        )
        for q in self.sample("limited"):
            if q["spec"]["terrain"] != "legacy":
                continue
            self.assertEqual(q["report"]["stop"], "empty-handed-at-camp")
        case = deepcopy(self.sample("limited")[0])
        e = next(
            d for d in case["examination"]["track"] if d["action"] == "Search wall"
        )
        case["examination"]["track"].append(e)
        with self.assertRaises(ValueError):
            audit.examine(case, "limited")
        case = next(q for q in self.sample("limited") if q["report"]["receipt"])
        with self.assertRaises(ValueError):
            audit.transfer(case | {"report": case["report"] | {"changes": []}})

    def test_two_different_locations(self):
        test = data(proof.PUBLIC / "positions.csv")
        self.assertEqual(len(test), 12)
        self.assertEqual(
            Counter((x["mode"], int(x["dead"])) for x in test),
            {
                (k, int(k == "legacy")): 3
                for k in ("legacy", "surface", "edge", "near-edge")
            },
        )
        for x in test:
            if x["mode"] == "near-edge":
                self.assertGreater(int(x["edge"]), 0)
                self.assertFalse(x["stepped"])
            else:
                self.assertEqual(x["stepped"], x["fall"])
                self.assertLess(int(x["stepped"]), int(x["down"]))

    def test_actually_carry_it_back(self):
        for k in ("field", "magus", "focus", "probe", "matched"):
            trials = self.sample(k)
            self.assertEqual(len(trials), 16)
            self.assertTrue(all(not t["report"]["gaps"] for t in trials))
            self.assertTrue(
                all(max(t["examination"]["time"].values()) < 3600 for t in trials)
            )
        self.assertEqual(
            sum(bool(t["report"]["receipt"]) for t in self.sample("magus")), 16
        )
        self.assertEqual(
            sum(bool(t["report"]["receipt"]) for t in self.sample("field")), 11
        )
        self.assertEqual(
            sum(bool(t["report"]["receipt"]) for t in self.sample("clear")), 4
        )
        self.assertEqual(
            sum(bool(t["report"]["receipt"]) for t in self.sample("team")), 0
        )
        case = deepcopy(self.sample("magus")[0])
        v = case["examination"]["track"]
        next(e for e in v if e["action"] == "describe route")["feet"] = 50
        with self.assertRaises(ValueError):
            proof.road_records.row("magus", case)
        case = deepcopy(self.sample("magus")[0])
        case["treatment"]["fees"] = []
        with self.assertRaises(ValueError):
            audit.examine(case, "magus")
        e = deepcopy(
            next(
                t
                for t in self.sample("probe")
                if any(
                    m.get("interaction") == "probe apparent barrel"
                    for m in t["examination"]["track"]
                )
            )
        )
        next(
            k
            for k in e["examination"]["track"]
            if k.get("interaction") == "probe apparent barrel"
        )["opened"] = True
        with self.assertRaises(ValueError):
            proof.road_records.row("probe", e)

    def test_thresholds_are_not_rates(self):
        rolls = range(1, 21)
        self.assertEqual(sum(max(10, k) + 10 >= 20 for k in rolls), 20)
        self.assertEqual(sum(k + 5 >= 20 for k in rolls), 6)
        self.assertEqual(sum(k + 13 >= 15 for k in rolls), 19)
        self.assertEqual(sum(k + 4 >= 15 for k in rolls), 10)
        self.assertEqual(
            sum(k + 4 + b >= 15 for k, b in product(rolls, range(1, 5))), 50
        )
        self.assertEqual(sum(k - 1 >= 15 for k in rolls), 5)

    def test_paired_study_and_actual_time(self):
        rows = data(proof.PUBLIC / "dice.csv")
        self.assertEqual(len(rows), 16)
        self.assertEqual(sum(int(t["swap"]) for t in rows), 8)
        for t in rows:
            self.assertEqual(
                int(t["guidedAt"]) - int(t["originalAt"]), 6 * int(t["swap"])
            )
            self.assertEqual(t["usedRoll"], t["originalRoll"])
            self.assertEqual(
                int(t["matchedTotal"]), int(t["usedRoll"]) + 4 + int(t["d4"])
            )
        ex = next(
            e
            for r in self.sample("matched")
            for e in r["examination"]["track"]
            if "pairedAt" in e
        )
        with self.assertRaises(ValueError):
            audit.confirm_check(27122301, ex | {"pairedAt": ex["at"]}, "warlock")

    def test_preview(self):
        self.assertEqual(steading_choices.render(), steading_choices.PAGE.read_bytes())
