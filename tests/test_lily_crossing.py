import unittest
from fractions import Fraction as F

from strength.adventure import lily_crossing as case
from strength.adventure.captive_report import data


class Walkout(unittest.TestCase):
    def test_exit_does_not_substitute_for_entry(self):
        result = case.verify()
        self.assertIn(result, case.grid.MODES)
        records = data(case.PUBLIC / "passage.csv.gz")
        table = {
            (
                r["mode"],
                r["identity"],
                r["variant"],
                int(r["batch"]),
                r["entry"],
                r["policy"],
            ): r
            for r in records
        }
        self.assertEqual(len(table), len(records))
        for key, r in table.items():
            mode, n, v, b, s, k = key
            self.assertEqual(r["rankEligible"], "False")
            self.assertEqual(r["main"] == "True", mode == result and k == "steady")
            self.assertLessEqual(int(r["secure"]), int(r["cured"]))
            other = table[mode, "Ref", "", b, s, k]
            for label, price in (("equal", 9), ("lost", 3)):
                amount = int(r[label + "Known"])
                self.assertEqual(
                    int(r[label + "Conditional"]) - amount,
                    (int(r["cured"]) - int(r["secure"])) * price,
                )
                value = F(r[label + "Observed"])
                self.assertEqual(
                    value, F(amount - int(other[label + "Known"]), 48 * int(r["n"]))
                )
                self.assertTrue(F(r[label + "Low"]) <= value <= F(r[label + "High"]))
            if not b:
                for col in (
                    "entered",
                    "arrived",
                    "secure",
                    "doorTime",
                    "casts",
                    "midnight",
                    "units3",
                    "units5",
                    "equalKnown",
                    "lostKnown",
                ):
                    self.assertEqual(
                        int(r[col]),
                        sum(int(table[mode, n, v, i, s, k][col]) for i in (1, 2)),
                    )

    def test_clocks(self):
        self.assertEqual(case.unit_costs(), {"equal": 9, "lost": 3})
        for mode, grounds in (
            ("square", [30, 30, 30, 30]),
            ("alternating", [25, 30, 30, 30, 10]),
        ):
            fixture = {
                "legs": {
                    "room": [15],
                    "down": [30],
                    "grounds": grounds,
                    "glass": [15, 15, 10],
                    "below": [30],
                    "pool": [5],
                    "out": [5],
                    "up": [30],
                    "back": [15, 15, 10],
                },
                "reach": 12 + 6 * len(grounds),
                "meet": 42,
                "escort": 36,
            }
            case.audit(mode, 5, fixture)
            self.assertRaises(
                case.grid.RangeConflict,
                case.audit,
                mode,
                5,
                {**fixture, "reach": fixture["reach"] - 6},
            )
