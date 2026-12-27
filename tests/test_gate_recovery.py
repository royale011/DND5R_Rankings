from collections import Counter
from pathlib import Path
from unittest import TestCase

from strength.adventure import gate_recovery as g
from strength.adventure import gate_witness as w
from strength.adventure.captive_report import data


class Wounded(TestCase):
    def test_ref_and_observer(self):
        source = "adventure/martial_resources.mjs"
        before = Path(g.HERE / "martial_resources.mjs").read_bytes()
        self.assertIn(b"inventoryRevision,state", before)
        after = g.include_health({source: before})
        for key in (
            b"prone:!!actor.prone",
            b"stable:!!actor.stable",
            b"successes:actor.successes",
            b"failures:actor.failures",
        ):
            self.assertNotIn(key, before)
            self.assertEqual(after[source].count(key), 1)
        self.assertRaises(ValueError, g.include_health, after)
        self.assertIn("logOrder.ledger", g.observer())
        self.assertRaises(ValueError, g.review, [])
        self.assertRaises(ValueError, w.group, [])

    def test_previous(self):
        g.build()
        front = {(x["version"], x["arm"], x["pace"], x["seed"]): x for x in g.cases()}
        self.assertEqual(len(front), 237)
        groups = {}
        rows = data(g.PUBLIC / "steps.csv.gz")
        for q in rows:
            tag = q["version"], q["arm"], q["pace"], q["seed"]
            exact = front[tag]
            self.assertEqual(
                (q["init"], q["initialDead"]), (exact["initiative"], exact["deadBy"])
            )
            self.assertEqual(groups.setdefault(tag, q["prefix"]), q["prefix"])
            self.assertLessEqual(int(q["out"]), int(q["entry"]))
            self.assertLessEqual(int(q["gains"]), int(q["waiters"]))
            self.assertLessEqual(int(q["watching"]), int(q["waiters"]))
            self.assertGreaterEqual(int(q["dead"]), int(q["firstDead"]))
            self.assertEqual(q["rankEligible"], "False")
            if q["plan"] == "wake":
                self.assertEqual(q["held"], "0")
                if int(q["awake"]):
                    self.assertGreater(int(q["sequence"]), 1)
            else:
                self.assertEqual(q["sequence"], "1")
        self.assertEqual(len(groups), 237)
        self.assertEqual(sum(int(q["cell"]) for q in rows), 6)
        self.assertEqual(sum(int(q["paid"]) for q in rows), 0)
        self.assertEqual(sum(int(q["grips"]) for q in rows), 42)

    def test_same_scene(self):
        w.build()
        prior = {
            (q["version"], q["arm"], q["pace"], q["seed"]): q
            for q in data(g.PUBLIC / "steps.csv.gz")
            if q["plan"] == "wake"
        }
        checks = Counter()
        for q in data(w.PUBLIC / "changes.csv.gz"):
            old = prior[q["version"], q["arm"], q["pace"], q["seed"]]
            self.assertEqual(
                (q["prefix"], q["oldGame"], q["original"]),
                (old["prefix"], old["game"], old["out"]),
            )
            self.assertGreaterEqual(int(q["actual"]), int(q["before"]))
            self.assertGreaterEqual(int(q["stop"]), int(q["start"]))
            checks[q["version"]] += 1
        self.assertEqual(checks, {"XMM": 135, "MM": 102})
