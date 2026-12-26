import json
import unittest
from collections import Counter
from copy import deepcopy

from strength.adventure import after_urn as replay
from strength.adventure.captive_report import data
from strength.adventure.validation import digest


class Survivors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.traces, cls.totals = replay.verify()
        cls.raw = {
            r["key"]: json.loads(r["payload"])
            for r in data(replay.PUBLIC / "receipts.csv.gz")
        }
        cls.pre = {digest(x["q"]): x for x, use in replay.cases() if use}

    def test_affected_only_and_unchanged_success(self):
        self.assertEqual(
            Counter(t["reason"] for t in self.traces),
            {"dust": 7, "wait": 4, "control": 4},
        )
        for t in self.traces:
            self.assertEqual(t["resumed"] - t["at"], 12 if t["reason"] == "wait" else 0)
        table = {
            (t["tactic"], t["plan"]): t for t in self.totals if t["batch"] == "both"
        }
        self.assertEqual(
            [
                [table[t, p]["confirmed"] for p in ("old", "self", "team")]
                for t in ("chase", "defend-chase")
            ],
            [[43, 46, 47], [34, 62, 65]],
        )

    def test_unobserved_casualty_cannot_be_dropped(self):
        for k, v in self.raw.items():
            if not any(e[1] == "urn-dust" for e in v["urn"]):
                continue
            bad = deepcopy(v)
            next(e for e in bad["urn"] if e[1] == "urn-dust")[3] = []
            with self.assertRaises(ValueError):
                replay.validate(self.pre[k], bad)
            return
        self.fail("no casualty")

    def test_paralysis_keeps_its_clock(self):
        for k, v in self.raw.items():
            if not any(e[1] == "urn-paralysis-ended" for e in v["urn"]):
                continue
            bad = deepcopy(v)
            bad["start"]["at"] = self.pre[k]["start"]["at"]
            with self.assertRaises(ValueError):
                replay.validate(self.pre[k], bad)
            return
        self.fail("no paralysis")
