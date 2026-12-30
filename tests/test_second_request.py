import json
import tempfile
import unittest
from pathlib import Path

from strength.adventure import second_request as again
from strength.adventure.captive_report import data


class Requests(unittest.TestCase):
    def test_frozen_and_revised(self):
        again.run()
        old = json.loads((again.PUBLIC / "evidence.json").read_bytes())
        with tempfile.TemporaryDirectory() as folder:
            version, rows = again.cross(Path(folder), 1)
            self.assertEqual(version, old["version"])
            self.assertEqual(len(again.measure(rows)), 54)
            saved = data(again.PUBLIC / "requests.csv.gz")
            prior = [t for t in saved if int(t["seed"]) in (37754101, 38174581)]
            self.assertEqual(prior, [{k: str(v) for k, v in t.items()} for t in rows])
            with self.assertRaises(ValueError):
                again.measure([*rows, rows[0]])

    def test_controls(self):
        table = data(again.PUBLIC / "totals.csv")
        self.assertEqual(len(table), 54)
        for t in table:
            self.assertEqual(t["sharedRolls"], t["n"])
            if t["plan"] in ("terms", "lead", "reverse"):
                self.assertEqual(t["shared"], t["n"])
            if t["plan"] in ("repeat", "overlap"):
                self.assertEqual(t["changed"], t["firstNo"])
                self.assertEqual(t["personal"], t["n"])
            if t["plan"] in ("single", "terms", "lead"):
                self.assertEqual(t["changed"], "0")
            self.assertEqual(t["rankEligible"], "False")
