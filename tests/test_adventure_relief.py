import copy
import json
import tempfile
import unittest
from pathlib import Path

from strength.adventure import relief_ledger as audit
from strength.adventure import relief_response as study


class FireAssistance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = audit.verify()
        cls.samples = {
            (r["mode"], r["label"]): r
            for r in audit.gate.read(audit.gate.PUBLIC / "relief.jsonl")
            if r["seed"] == 1535020
        }

    def test_one_party_cannot_authorize_the_other(self):
        old = self.samples["previous", "outside"]
        fixed = self.samples["separated", "outside"]
        self.assertEqual(old["flow"][0]["total"], 11)
        self.assertTrue(audit.inspect(old, "previous")["indirect"])
        with self.assertRaises(ValueError):
            audit.inspect(old, "separated")
        self.assertEqual(fixed["saved"], 3)
        self.assertFalse(audit.inspect(fixed, "separated")["launched"])
        self.assertIsNone(fixed["brief"])
        self.assertIsNone(fixed["vane"])
        self.assertEqual(self.samples["strict", "outside"]["lost"], 0)
        self.assertEqual(self.samples["strict", "outside"]["saved"], 0)

    def test_paid_magic_and_extra_fires(self):
        a = self.samples["separated", "outside-watch"]
        b = self.samples["tavern", "outside-watch"]
        self.assertEqual(a["saved"], b["saved"])
        self.assertTrue(a["fireOut"] and b["fireOut"])
        self.assertEqual(set(a["remaining"]), {"house-west", "house-east"})
        self.assertIsNone(a["vane"])
        self.assertTrue(b["vane"])
        bad = copy.deepcopy(b)
        next(e for e in bad["flow"] if e["act"] == "rain")["rank"] = 2
        with self.assertRaises(ValueError):
            audit.inspect(bad, "tavern")

    def test_actual_choice_to_decline(self):
        for mode in study.MODES:
            sample = self.samples[mode, "declined"]
            self.assertEqual((sample["saved"], sample["lost"]), (0, 3))
            self.assertEqual(sample["flow"], [])
        self.assertEqual(
            self.report["conditions"]["previous"]["old/outside"]["unauthorized"], 3
        )
        self.assertEqual(
            self.report["conditions"]["previous"]["fresh/outside"]["unauthorized"], 6
        )

    def test_rebuild_and_verify_actions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old = study.engine.build(root)
            jobs = [
                x
                for x in study.trials.original.cases(1535020)
                if x["label"] == "outside-watch"
            ]
            self.assertEqual(len(jobs), 1)
            manifest = json.loads(
                (audit.gate.PUBLIC / "relief-inputs.json").read_bytes()
            )
            for tag in ("previous", "separated", "tavern"):
                child = study.scene(root, old, tag)
                self.assertEqual(manifest["editions"][tag], child.name)
                (row,) = study.trials.one(child, jobs)
                self.assertEqual(
                    {"mode": tag, **row}, self.samples[tag, "outside-watch"]
                )
