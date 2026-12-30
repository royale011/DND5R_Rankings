"""Reject dropped dice, foreign proof and inconsistent passage results."""

import sys
import unittest
from pathlib import Path

import audit_cost
import crossing


class Observations(unittest.TestCase):
    def test_material_choices(self):
        entries = crossing.expected()["team-support"]
        expected = {
            "live": 90,
            "spend": 3300,
            "return": 706,
            "none": 422,
            "unused": 5082,
        }
        self.assertEqual(audit_cost.classes(entries, "packed"), expected)
        self.assertEqual(audit_cost.classes(entries, "swap"), expected)
        self.assertEqual(audit_cost.classes(entries, "dice")["live"], 1088)
        for field in (5, 6, 7):
            before = entries[0][field]
            entries[0][field] += 1
            self.assertRaises(ValueError, audit_cost.classes, entries, "packed")
            entries[0][field] = before

    def test_archived_inputs(self):
        audit_cost.check(folder)

    def test_missing_confirmation(self):
        d = audit_cost.read(folder / "measurements.json")
        d["ferry"]["packed"]["summary"]["live"] -= 1
        self.assertRaises(ValueError, audit_cost.derive, d)
        d = audit_cost.read(folder / "measurements.json")
        d["cave"][1]["rulers"].pop()
        self.assertRaises(ValueError, audit_cost.derive, d)


if __name__ == "__main__":
    folder = (
        Path(sys.argv.pop(1))
        if len(sys.argv) > 1 and sys.argv[1].startswith("/")
        else audit_cost.DEST
    )
    unittest.main()
