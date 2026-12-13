"""Native 2D route witnesses. Never claim that inferred terrain is printed."""

from __future__ import annotations
import json
from pathlib import Path
import copy
import tempfile
import unittest

from strength.adventure import cove_eye_edition as edition, eye_trials as trials
from strength.adventure import cove_trials, decision_report
from strength.adventure.live_pilot import ROOT, HERE, sha
from strength.adventure.validation import verify_bundle, digest


class Reconnaissance(unittest.TestCase):
    def test_cold_paid_eye_and_negative_conditions(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = edition.build(Path(tmp))
            archive = json.loads(
                (ROOT / "docs/work-notes/adventure-policy-evidence/decisions-20261213/eye.json").read_bytes()
            )
            self.assertEqual(folder.name, archive["plan"]["edition"])
            results = trials.run_one(folder, 622392)
            report = trials.check(622392, results)
            on = report["screened"]
            self.assertTrue(on["physical"] and on["vane"])
            self.assertEqual([s[1] for s in on["spent"]], ["Arcane Eye", "Dimension Door", "Dimension Door"])
            self.assertEqual(sum(step["feet"] for step in on["steps"]), 100)
            self.assertEqual(on["steps"][-1]["at"] - on["steps"][0]["at"], 42)
            for label in ("unknown", "exposed"):
                r = report["unmeasured" if label == "unknown" else label]
                self.assertTrue(r["unresolved"])
                self.assertFalse(r["visualized"])
                self.assertEqual(r["travel"], 0)
            self.assertTrue(report["blocked"]["first"])
            self.assertTrue(report["rockfall"]["first"])
            for label in ("no-report", "no-rest", "no-book", "unchanged"):
                self.assertFalse(report[label]["attempted"])
            with self.assertRaises(ValueError):
                fake = copy.deepcopy(results)
                fake[0]["untilThreat"] = "changed"
                trials.check(622392, fake)
            verify_bundle(folder, folder.name)
            verify_bundle(Path(tmp) / cove_trials.ADDRESS, cove_trials.ADDRESS)
            verify_bundle(Path(tmp) / cove_trials.NATIVE, cove_trials.NATIVE)

    def test_public_record_reconciles_crossings_and_gaps(self):
        base = ROOT / "docs/work-notes/adventure-policy-evidence/decisions-20261213"
        output = decision_report.verify(base)
        self.assertEqual(output, {"1E": 192, "2D": 1024, "3D": 512, "4B": 576})
        summary = json.loads((base / "eye.json").read_bytes())
        rows = list(map(json.loads, (base / "eye.jsonl").read_bytes().splitlines()))
        self.assertEqual(summary["observations"], digest(rows))
        self.assertEqual(summary["results"], trials.summary(rows))
        self.assertEqual(summary["plan"]["rules"], edition.sources())
        for n, v in summary["plan"]["program"].items():
            self.assertEqual(Path(n).name, n)
            self.assertEqual(sha((HERE / n).read_bytes()), v)
        self.assertEqual(summary["results"]["screened"]["witnessedBoth"], 32)
        self.assertEqual(summary["results"]["screened"]["dayVane"], {"True": 31, "None": 1})
        self.assertEqual(summary["results"]["screened"]["spent"], 96)
