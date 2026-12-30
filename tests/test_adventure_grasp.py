"""Replay the input schedule, then test corner cases and deliberately altered receipts."""

import csv
import json
import unittest
from copy import deepcopy

from strength.adventure import grasp_audit as audit
from strength.adventure import grasp_report as report
from strength.adventure import grid_policy as grid

ROOT = report.PUBLIC


def records(label):
    with (ROOT / (label + ".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


class HeldSapphire(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = records("cases")
        cls.pools = {}
        for phase in ("ready", "field", "care", "escape"):
            positions = json.loads((ROOT / (phase + ".json")).read_bytes())
            pool = list(
                map(json.loads, (ROOT / (phase + ".jsonl")).read_bytes().splitlines())
            )
            states = {}
            # Human tables group by ruler. The ledger follows the native
            # batch order. Associate by the full signed content, never line number.
            evidence = {
                report.digest({"first": pool[i], "after": pool[j]}): (pool[i], pool[j])
                for i, j in positions
                if j is not None
            }
            for r in cls.rows:
                if r["phase"] != phase or r["withdrawn"] != "1":
                    continue
                states[r["grid"], r["seat"], r["rider"], r["plan"], int(r["seed"])] = (
                    evidence[r["proof"]]
                )
            cls.pools[phase] = states

    def test_end_to_end(self):
        status = report.verify()
        self.assertFalse(status["rankEligible"])
        self.assertEqual(status["grid"], {"primary": "square", "quarantined": {}})
        self.assertEqual(status["matchedOld"], 104)
        self.assertEqual(
            status["cases"],
            {
                "force": 1768,
                "ready": 2184,
                "field": 1920,
                "escape": 416,
                "care": 204,
                "side": 360,
            },
        )
        self.assertEqual(len(self.rows), 6852)

    def test_rule_is_conditional_on_reaching_the_object(self):
        chances = {
            (x["seat"], x["rage"], x["disadvantage"], x["inspiration"]): x["passed"]
            for x in report.chances()
        }
        self.assertEqual(chances["Wizard", 0, 0, 0], 200)
        self.assertEqual(chances["Ref", 0, 0, 0], 600)
        self.assertEqual(chances["Barbarian", 1, 0, 0], 3190)
        self.assertEqual(chances["Barbarian", 1, 1, 0], 2200)
        self.assertEqual(chances["Barbarian", 1, 0, 1], 3796)
        self.assertEqual(chances["Guard", 0, 0, 1], 2900)
        self.assertFalse(
            any(r["captured"] == "1" for r in self.rows if r["plan"] == "closed")
        )

    def test_different_landing_is_not_a_reason_to_switch_rulers(self):
        self.assertEqual(
            audit.reach("square", [145, 100, 5], [150, 110, 0], [155, 110, 0]),
            [150, 105, 5],
        )
        for m in grid.MODES:
            with self.assertRaises(grid.RangeConflict):
                audit.reach(m, [140, 100, 5], [150, 110, 0], [155, 110, 0])
            self.assertEqual(
                audit.reach(m, [140, 100, 5], [150, 110, 0], [145, 110, 0]),
                [145, 105, 5],
            )
        self.assertEqual(len(records("adjacent")), 120)

    def test_no_hidden_information_or_unpaid_treatment(self):
        (m, role, job, plan, seed), (first, p) = next(
            (k, deepcopy(v)) for k, v in self.pools["care"].items() if k[3] == "assess"
        )
        key = ("care", role, job, plan, seed)
        f = first["after"]
        who = p["grasp"]["rider"]
        cls = p["grasp"]["role"]
        audit.decision(key, f, p, role, who, first["prior"]["night"])
        bad = deepcopy(p)
        bad["briefing"]["facts"]["holder"] = "dragon"
        with self.assertRaises(ValueError):
            audit.decision(key, f, bad, role, who, first["prior"]["night"])
        p["debits"].pop(0)
        with self.assertRaises(ValueError):
            audit.consume(
                key, m, {"world": {"situation": {"grasp": {}}}}, f, p, who, cls
            )

    def test_cannot_release_twice_or_after_own_turn(self):
        (m, role, job, plan, seed), (first, p) = next(
            (k, deepcopy(v))
            for k, v in self.pools["ready"].items()
            if k[1] == "Barbarian"
            and k[2] == "guest"
            and k[3] == "prepare"
            and any(e.get("reaction") for e in v[1]["events"])
        )
        key = ("ready", role, job, plan, seed)
        who = p["grasp"]["rider"]
        q = {
            "world": {"situation": {"grasp": report.ledger.ready.settings(plan, False)}}
        }
        audit.consume(key, m, q, first["after"], p, who, role)
        t = next(v for v in p["events"] if v["op"] == "check")
        bad = deepcopy(p)
        bad["events"].append(t)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            audit.consume(key, m, q, first["after"], bad, who, role)
        t["reaction"]["at"] += 6
        with self.assertRaisesRegex(ValueError, "reaction"):
            audit.consume(key, m, q, first["after"], p, who, role)

    def test_local_arrival_is_not_a_delivery(self):
        rows = [
            r
            for r in records("motion")
            if r["grid"] == "square" and r["seat"] == "Barbarian"
        ]
        self.assertEqual(sum(int(r["aliveWithGem"]) for r in rows), 19)
        self.assertFalse(
            any(r["installed"] == "1" for r in self.rows if r["stage"] == "foot-stop")
        )
        (m, *_), (_first, p) = next(
            (k, deepcopy(v))
            for k, v in self.pools["escape"].items()
            if v[1]["stage"] == "foot-stop"
            and any(a["op"] == "walk" for a in v[1]["events"])
        )
        nxt = next(e for e in p["events"] if e["op"] == "walk")
        nxt["paid"] = 0
        with self.assertRaises(grid.RangeConflict):
            audit.foot(m, p, p["grasp"]["rider"])

    def test_both_waves_and_every_stop_are_visible(self):
        rows = records("waves")
        for r in rows:
            if r["phase"] == "field":
                self.assertEqual(int(r["records"]), 32)
                self.assertEqual(
                    sum(
                        int(r[n])
                        for n in (
                            "firstInstalled",
                            "firstOpen",
                            "westPending",
                            "shoreAlert",
                            "withdrawn",
                        )
                    ),
                    32,
                )
        for r in records("choices"):
            self.assertEqual(int(r["entry"]) + int(r["pending"]), int(r["withdrawn"]))
            self.assertEqual(
                sum(int(r[n]) for n in ("safe", "dead", "unresolvedInRoom")),
                4 * int(r["entry"]),
            )
        self.assertEqual(len(records("care")), 68)
        self.assertEqual(len(records("fresh")), 384)
