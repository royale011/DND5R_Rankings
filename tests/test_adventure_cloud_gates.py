"""The key holder, the creator of a passage and its travellers need not coincide."""

import unittest
from fractions import Fraction

from strength.adventure import cloud_gate_report as gates
from strength.adventure.captive_report import data
from strength.adventure.sentinel_gate import before_help


class Handover(unittest.TestCase):
    def test_complete_replay(self):
        self.assertEqual(gates.verify(), {"primary": "square", "quarantined": {}})

    def test_an_open_route_does_not_disrupt_a_gate(self):
        rows = data(gates.PUBLIC / "handover.csv")
        self.assertEqual(len(rows), 96)
        for r in rows:
            self.assertEqual(int(r["transit"]), int(r["policy"] != "overlap"))
            self.assertEqual(int(r["gates"]), 1 + int(r["forced"]))
            self.assertEqual(int(r["seconds"]), int(r["brief"]) * 12)
            self.assertEqual(bool(int(r["checks"])), bool(int(r["brief"])))

    def test_exact_risk(self):
        self.assertEqual(before_help(1)[:3], (Fraction(2, 5), Fraction(3, 5), 0))
        for hp in (12, 17, 37):
            hit, down, stop, n = before_help(hp)
            self.assertEqual(hit + down + stop, 1)
            self.assertEqual(hit, Fraction(2, 5) * n)
            self.assertGreater(down, 0)
            self.assertLess(down, Fraction(1, 10))
