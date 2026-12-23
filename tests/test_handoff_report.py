"""Mutation tests for observed contacts, shared tools, and actual crossing."""

import json
import unittest
from collections import Counter
from copy import deepcopy

from strength.adventure import handoff_audit as audit
from strength.adventure import handoff_cask as cask
from strength.adventure import handoff_report as report
from strength.adventure.captive_report import data
from strength.adventure.validation import digest


class Transfers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h = report.verify()
        cls.records = data(report.PUBLIC / "receipts.csv.gz")

    def read(self, tag, condition=lambda v: True):
        for x in self.records:
            if x["name"] == tag:
                v = json.loads(x["payload"])
                if condition(v):
                    yield v

    def test_versions_and_negative_cases(self):
        self.assertFalse(self.h["rankEligible"])
        self.assertFalse(self.h["scoresWritten"])
        self.assertEqual(len(self.records), 13243)
        with self.assertRaises(ValueError):
            report.replay(self.records[1:], self.h["programs"])

    def test_witness_only_on_failed_study(self):
        rows = data(report.PUBLIC / "casks.csv")
        self.assertEqual(
            Counter((r["kind"], r["latch"], r["strict"], r["delivered"]) for r in rows),
            {
                ("probe", "ordinary", "0", "1"): 5,
                ("probe", "ordinary", "1", "1"): 11,
                ("probe", "locked", "0", "0"): 5,
                ("touch", "ordinary", "0", "1"): 1,
                ("touch", "ordinary", "1", "1"): 2,
                ("touch", "locked", "0", "0"): 1,
            },
        )
        v = next(
            self.read("cask", lambda z: z["kind"] == "probe" and z["latch"] == "locked")
        )
        parent = cask.before()
        key = digest(v["spec"])
        for field, value in [
            ("located", True),
            ("opened", True),
            ("observer", "rogue"),
        ]:
            t = deepcopy(v)
            next(
                e
                for e in t["examination"]["track"]
                if "observer" in e and e.get("interaction") == "probe apparent barrel"
            )[field] = value
            with self.assertRaises(ValueError):
                audit.cask(t, parent["probe", key], parent["field", key])

    def test_kit_and_item_do_not_travel_with_words(self):
        z = next(
            self.read(
                "wall",
                lambda v: (
                    v["receipt"]
                    and any(e[2] == "pass-jade" for e in v["timeline"])
                    and any(t[2] == "tools" for t in v["checked"])
                ),
            )
        )
        for t in (
            z | {"loan": []},
            z | {"timeline": [e for e in z["timeline"] if e[2] != "pass-jade"]},
            z | {"holder": None},
        ):
            with self.assertRaises(ValueError):
                audit.gallery(t, True)
        z["checked"][0][4] = 0
        with self.assertRaises(ValueError):
            audit.gallery(z, True)

    def test_conditional_not_a_win_rate(self):
        table = data(report.PUBLIC / "museum.csv")
        standard = {
            t["subject"]: t
            for t in table
            if t["program"] == "wall"
            and t["batch"] == t["team"] == "both"
            and t["choice"] == "relay"
        }
        self.assertEqual(len(standard), 14)
        for name in ("Artificer", "Rogue"):
            t = standard[name]
            self.assertEqual((t["paired"], t["refDeliveries"]), ("96", "83"))
            self.assertLess(float(t["netLowPP"]), 0)
            self.assertGreater(float(t["netHighPP"]), 0)

    def test_gate_needs_knowledge_and_custody(self):
        for mode, missing in (("key", "why"), ("voice", "holds")):
            z = next(self.read("2E", lambda x: x["q"]["kind"] == mode and x["passed"]))
            path = z["phases"][0]["sequence"]
            self.assertFalse(path[1][1][missing])
            path[2][1][missing] = False
            with self.assertRaises(ValueError):
                audit.gate(z)
        p = next(self.read("reserve", lambda r: r["passed"]))
        p["proof"]["custodian"] = "wizard"
        with self.assertRaises(ValueError):
            audit.gate(p)

    def test_recovery_does_not_disrupt_a_node(self):
        saved = list(
            self.read("rescue", lambda r: any(p.get("down") for p in r["phases"]))
        )
        self.assertEqual(len(saved), 8)
        self.assertTrue(all(v["passed"] and len(v["halted"]) < 2 for v in saved))
        t = deepcopy(saved[0])
        t["halted"] = ["g33", "g31"]
        with self.assertRaises(ValueError):
            audit.gate(t)

    def test_pursuit_requires_a_real_opportunity(self):
        z = next(self.read("guards", lambda r: r["passage"]))
        for t in (
            z | {"trail": []},
            z | {"line": [e for e in z["line"] if e[2] != "2e-disengage"]},
        ):
            with self.assertRaises(ValueError):
                audit.gate(t)
        z["shots"][0][3] = 20
        with self.assertRaises(ValueError):
            audit.gate(z)

    def test_no_early_save_or_refunded_treatment(self):
        z = next(
            self.read(
                "guards", lambda r: any(e["kind"] == "approach-save" for e in r["care"])
            )
        )
        next(e for e in z["care"] if e["kind"] == "approach-save")["at"] -= 1
        with self.assertRaises(ValueError):
            audit.gate(z)
        z = next(
            self.read(
                "guards", lambda r: any(e["kind"] == "healing" for e in r["care"])
            )
        )
        with self.assertRaises(ValueError):
            audit.gate(z | {"spells": []})

    def test_multiattack_changes_target_only_after_knockout(self):
        def switches(v):
            return any(len({e[0] for e in a[3]}) > 1 for a in v["salvos"])

        v = next(self.read("guards", switches))
        steps = next(t[3] for t in v["salvos"] if len({e[0] for e in t[3]}) > 1)
        j = next(i for i in range(1, len(steps)) if steps[i][0] != steps[i - 1][0])
        self.assertEqual(steps[j - 1][3], 0)
        steps[j][0] = steps[j - 1][0]
        with self.assertRaises(ValueError):
            audit.gate(v)
