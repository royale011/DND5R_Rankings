"""Independent mission receipts and negative controls for interrupted observations."""

import json
import subprocess
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from strength.adventure import (
    day_evidence,
    mission_outcomes,
    mission_plan,
    mission_replay,
    mountain_return_edition,
)
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import encode, verify_bundle


def simulate(day, folder, labels):
    args = ["node", "--v8-pool-size=1", str(mission_plan.PROGRAMS[day])]
    chosen = [mission_plan.request(day, *k) for k in labels]
    if day == "1E":
        args.append(str(folder))
        data = chosen
    else:
        args.extend([day, str(folder)])
        data = {"day": day, "cases": chosen}
    raw = subprocess.check_output(args, cwd=ROOT, input=encode(data), timeout=90)
    return list(map(json.loads, raw.splitlines())), mission_replay.judge(day, labels, raw)


class NativeOutcomes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        root = Path(work.name)
        for day, builder, names in (
            ("1E", mountain_return_edition, [("card", 946723), ("ordinary", 946767)]),
            ("3D", day_evidence.DAYS["3D"][0], [("without-screen", 946724), ("without-fourth", 946724)]),
            ("4B", day_evidence.DAYS["4B"][0], [("no-bonds-indifferent", 946721), ("both-bonds", 946721)]),
        ):
            (root / day).mkdir()
            folder = builder.build(root / day)
            verify_bundle(folder, mission_plan.ADDRESSES[day])
            setattr(cls, "day" + day, simulate(day, folder, names))

    def test_entrance_survives_cutoff_without_an_imputed_retreat(self):
        raw, rows = self.day1E
        self.assertTrue(raw[0]["first"]["active"])
        self.assertIsNone(raw[0]["end"]["native"]["entrance"]["met"])
        self.assertEqual(rows[0]["parts"], {"entrance": True, "withdrawal": None})
        self.assertEqual((rows[0]["lower"], rows[0]["upper"], rows[0]["value"]), ("1/2", "1", None))
        self.assertEqual(len(rows[0]["proof"]["throughStop"]["deaths"]), 2)

    def test_passenger_reaches_the_same_zone_on_a_paid_lift(self):
        raw, rows = self.day1E
        self.assertEqual(rows[1]["value"], "1")
        self.assertEqual(rows[1]["proof"]["throughStop"]["carried"], {"rogue": "warlock"})
        self.assertEqual(rows[1]["proof"]["lastCrossing"], 73)
        self.assertGreaterEqual(rows[1]["proof"]["confirmedAt"], 73)
        for fault in ("load", "relocate", "original", "dead", "entry"):
            r = deepcopy(raw[1])
            if fault == "load":
                next(h for h in r["history"] if h["action"] == "lift")["main"] = 0
            elif fault == "relocate":
                r["moves"] = [m for m in r["moves"] if len(m["ids"]) != 2]
            elif fault == "original":
                for name in ("first", "end"):
                    r[name]["actors"][-1]["id"] = "extra"
            elif fault == "dead":
                for name in ("first", "end"):
                    r[name]["actors"][-1]["dead"] = True
            else:
                r["history"] = [x for x in r["history"] if x["action"] != "passed-door"]
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                mission_outcomes.mountain(r)

    def test_involuntary_drop_requires_a_real_blow_and_never_closes_the_passage(self):
        raw, rows = self.day3D
        self.assertEqual(len(rows[0]["proof"]["dropped"]), 1)
        self.assertFalse(rows[0]["parts"]["seal"])
        self.assertFalse(rows[1]["parts"]["extraction"])
        self.assertEqual(rows[1]["proof"]["entered"], 3)
        self.assertEqual(rows[1]["proof"]["alive"], 4)
        r = deepcopy(raw[0])
        next(x for x in r["inventory"] if x.get("automatic"))["at"] += 1
        with self.assertRaisesRegex(ValueError, "automatic drop"):
            mission_outcomes.encounter("3D", r)

    def test_giving_real_sureties_changes_the_occurrence_of_checks(self):
        raw, rows = self.day4B
        self.assertEqual([r["proof"]["persuasion"] for r in rows], [4, 0])
        self.assertEqual([r["parts"]["hostage"] for r in rows], [False, True])
        r = deepcopy(raw[0])
        r["case"]["bringBonds"] = True
        with self.assertRaisesRegex(ValueError, "guarantees"):
            mission_outcomes.encounter("4B", r)

    def test_independent_terms_and_batch_identity(self):
        terms = mission_outcomes.verdict("3A", {"force1": True, "force2": False, "locator": None}, {})
        self.assertEqual((terms["lower"], terms["upper"]), ("9/20", "11/20"))
        self.assertFalse(terms["rankEligible"])
        with self.assertRaises(ValueError):
            mission_outcomes.verdict("3A", {"force1": 1, "force2": False, "locator": None}, {})
        with self.assertRaises(ValueError):
            mission_replay.summarize("3A", [])
        for day in mission_plan.SIZES:
            cases = mission_plan.design(day)
            self.assertEqual(len(set(cases)), len(cases))
            self.assertEqual(cases, [c for i in range(len(cases)) for c in mission_replay.batch(day, i)])
