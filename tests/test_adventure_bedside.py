import json
import lzma
import unittest
from copy import deepcopy
from fractions import Fraction

from strength.adventure import bedside_day as day
from strength.adventure import bedside_outcomes as later
from strength.adventure import bedside_report as first
from strength.adventure.captive_report import data


class Bedside(unittest.TestCase):
    def test_first_contact(self):
        self.assertEqual(first.verify(), 180)
        self.assertEqual(day.verify(), 108)
        self.assertEqual(later.verify(), 310)

    def test_no_shortcut_on_long_rest_or_on_a_miss(self):
        with lzma.open(first.PUBLIC / first.TAPE) as f:
            z = next(
                t
                for t in map(json.loads, f)
                if t["q"]["retry"] == 26
                and t["q"]["bed"] == "attack"
                and t["q"]["searchAfter"] == 0
            )
        events = z["relief"]["bedside"]
        shots = [t for t in events if t["kind"] == "relief-attack"]
        result = [t for t in events if t["kind"] == "relief-reaction"]
        self.assertEqual(
            first.audit_attack(shots[0], result[0], "attack", (0, True)), 0
        )
        self.assertEqual(
            first.audit_attack(shots[1], result[1], "attack", (0, True)), 1
        )
        self.assertEqual(result[1]["failed"], 2)
        self.assertFalse(result[1]["stable"])
        with self.assertRaises(ValueError):
            first.audit_attack(shots[1], result[1] | {"failed": 1}, "attack", (0, True))
        bad = deepcopy(shots[0])
        bad["steps"].pop()
        bad["checks"].pop()
        with self.assertRaises(ValueError):
            first.audit_attack(bad, result[0], "attack", (0, True))

    def test_no_rescue_from_rolling_a_save(self):
        self.assertEqual(
            later.natural(0, 2), (Fraction(7, 80), Fraction(1, 8), Fraction(63, 80))
        )
        self.assertEqual(later.natural(0, 0)[2], Fraction(3239, 8000))
        self.assertGreater(day.pulse(11), day.pulse(17))
        self.assertLess(day.pulse(11), Fraction(3, 4))
        for n in (-1, 3):
            with self.assertRaises(ValueError):
                later.natural(n, 0)

    def test_same_branch_keeps_same_intervention(self):
        rows = data(later.PUBLIC / "pair.csv")
        self.assertEqual(len(rows), 216)
        for treatment in ("turn", "both"):
            for policy in ("ordinary", "advance"):
                for watch in ("check", "attack", "finish"):
                    matches = [
                        r
                        for r in rows
                        if r["guard"] == watch
                        and r["aid"] == treatment
                        and r["policy"] == policy
                    ]
                    self.assertEqual(len(matches), 18)
                    self.assertTrue(all(r["rankEligible"] == "False" for r in matches))
                    if treatment == "turn":
                        self.assertFalse(any(r["change"] == "before" for r in matches))
        early = [
            r for r in data(later.PUBLIC / "remedies.csv") if r["node"] == "before"
        ]
        self.assertEqual(len(early), 26)
        self.assertTrue(all(t["newCost"] == "4" for t in early))

    def test_each_stage_checks_its_own_rule(self):
        rows = data(day.PUBLIC / "delivery.csv")
        self.assertEqual(sum(r["stop"] == "partial-handoff" for r in rows), 6)
        self.assertEqual(sum(int(r["returned"]) for r in rows), 52)
        self.assertEqual(sum(int(r["reunited"]) for r in rows), 46)
        self.assertTrue(
            all(
                int(r["verified"]) == 45 * int(r["gates"]) + 10 * int(r["through"])
                for r in rows
            )
        )
