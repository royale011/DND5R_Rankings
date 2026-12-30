"""What happened after the party spent more of its spell slots in the court?"""

import json
import unittest

from strength.adventure import bargain_probe
from strength.adventure import bargain_report as results
from strength.adventure.captive_report import data
from strength.adventure.validation import digest


class Negotiation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plans = results.verify()
        cls.samples = {
            r["key"]: json.loads(r["payload"])
            for r in data(results.PUBLIC / "receipts.csv.gz")
        }

    def test_replayed_the_unaffected_too(self):
        self.assertEqual(len(self.samples), 512)
        z = {(t["tactic"], t["plan"]): t for t in self.plans if t["batch"] == "both"}
        self.assertEqual([t["replayed"] for t in z.values()], [128] * 4)
        for plan in ("team", "self"):
            self.assertEqual(z["chase", plan]["before"], 41)
            self.assertEqual(z["defend-chase", plan]["before"], 32)
            self.assertGreater(
                z["defend-chase", plan]["confirmed"], z["chase", plan]["confirmed"]
            )
        self.assertTrue(all(t["lost"] == 0 for t in z.values()))

    def test_half_hp_is_project_specific(self):
        old = next(
            v
            for v in bargain_probe.subjects()
            if v["q"]["level"] == 10
            and v["q"]["seed"] == 310025
            and v["q"]["tactic"] == "defend-chase"
        )

        def get(label):
            return self.samples[digest(old["q"] | {"plan": label})]

        a, b = get("self"), get("team")
        self.assertEqual(a["leverage"][-1][-1], 34)
        self.assertFalse(a["passed"])
        self.assertEqual(b["leverage"][1], [120, "cleric", 49, 9, 40])
        self.assertEqual(b["proof"]["at"], 210)
        stripped = [s for s in b["spells"] if s[1] != "cleric" or s[5] != "phaia"]
        with self.assertRaises(ValueError):
            results.check(b | {"spells": stripped}, old, "team")
        with self.assertRaises(ValueError):
            results.check(b | {"terms": b["terms"][:1]}, old, "team")
