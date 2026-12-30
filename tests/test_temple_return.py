"""Receipt-only checks. An optional rescue is never a new observation or award in the primary group."""

import csv
import gzip
import json
import unittest
from collections import Counter
from pathlib import Path

from strength.adventure import seagrow_check as contact
from strength.adventure import temple_return as rescue
from strength.adventure.live_pilot import sha
from strength.storage import ROOT

DATA = ROOT / "docs/work-notes/seagrow-20261218"


class Timing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = contact.load(DATA / "contact.json.gz")
        cls.trials = contact.load(DATA / "temple.json.gz")

    def test_source_and_primary(self):
        x = self.source
        self.assertFalse(x["rankEligible"])
        self.assertEqual(sha((DATA / "contact.csv").read_bytes()), x["summary"])
        self.assertEqual(sha(contact.INPUT.read_bytes()), x["inputs"])
        self.assertEqual(sha((contact.HERE / "seagrow_check.mjs").read_bytes()), x["script"])
        self.assertEqual(contact.PINS, x["pins"])
        rebuilt = contact.classify(x["results"])
        with (DATA / "contact.csv").open(encoding="utf-8-sig") as f:
            self.assertEqual(list(csv.DictReader(f)), [{n: str(v) for n, v in r.items()} for r in rebuilt])
        self.assertEqual(sum(x["first"] is not None for x in self.source["results"]), 449)
        self.assertEqual(sum(x["back"] is not None for x in self.source["results"]), 122)
        self.assertEqual(sum(x["terminal"] for x in self.source["results"]), 49)
        known = [z for z in self.source["results"] if z["first"] is not None and z["delivery"] is not None]
        self.assertEqual(len(known), 2)
        self.assertTrue(all(z["back"] is not None and not z["terminal"] for z in known))

    def test_no_early_rescue_or_free_gift(self):
        doc = self.trials
        self.assertEqual(doc["source"], contact.PINS[rescue.LOC])
        self.assertEqual(doc["script"], sha((rescue.HERE / "temple_return.mjs").read_bytes()))
        self.assertFalse(doc["rankEligible"])
        by = {contact.key(r): r for r in self.source["results"]}
        expected = {contact.key(v) for v in by.values() if v["terminal"]}
        self.assertEqual({contact.key(x) for x in doc["cases"] if x["terminal"]}, expected)
        self.assertEqual(
            Counter(v["mode"] for v in doc["results"]),
            Counter({"stay": 49, "one-before": 49, "exact": 49, "return": 49, "ineligible": 3}),
        )
        self.assertEqual(len(set((v["mode"], v["index"]) for v in doc["results"])), 199)
        for r in doc["results"]:
            c = doc["cases"][r["index"]]
            self.assertEqual(c, by[contact.key(c)])
            if r["mode"] == "ineligible":
                self.assertTrue(r["rejected"])
                self.assertFalse(c["terminal"])
                continue
            self.assertTrue(c["terminal"] and not c["dead"] and all(c["stable"]))
            self.assertEqual(r["rescuedAt"] - r["origin"], 1800)
            self.assertTrue(r["unchangedSlots"])
            self.assertIn(r["ready"] - r["origin"], (3600, 7200, 10800, 14400))
            if r["mode"] == "stay":
                self.assertIsNone(r["received"])
                self.assertEqual(r["observed"], 0)
            elif r["mode"] == "exact":
                self.assertEqual(r["returned"], 64800)
                self.assertIsNone(r["observed"])
                self.assertIsNone(r["received"])
            else:
                self.assertLess(r["returned"], 64800)
                if r["mode"] == "one-before":
                    self.assertEqual(r["returned"], 64799)
                self.assertEqual(r["received"], 64800)
                self.assertEqual(r["observed"], 32.5)
                self.assertGreater(r["tarakAt"], r["received"])

    def test_mismatched_primary_rejected(self):
        rows = self.source["results"]
        with self.assertRaises(ValueError):
            contact.classify(rows[:-1] + [rows[0]])
        with self.assertRaises(ValueError):
            contact.classify([dict(rows[0], terminal=True, dead=["wizard"])] + rows[1:])
