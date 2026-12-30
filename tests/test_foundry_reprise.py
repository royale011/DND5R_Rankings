import unittest
from dataclasses import replace
from fractions import Fraction as F

from strength.adventure import foundry_handoff as escort
from strength.adventure import foundry_reprise as case
from strength.adventure.captive_report import data
from strength.adventure.grid_policy import RangeConflict


class PairedEncounters(unittest.TestCase):
    def test_event_and_identity(self):
        info = case.build()
        self.assertEqual(info["primary"], "square")
        self.assertFalse(info["quarantined"])
        escort.build()
        starts = {
            (e["entry"], e["seed"]): e for e in data(case.PUBLIC / "arrival.csv.gz")
        }
        for t in data(case.PUBLIC / "paired.csv.gz"):
            before = starts[t["entry"], t["seed"]]
            self.assertEqual(before["asleep"], "1")
            self.assertEqual(before["atRisk"], "0")
            self.assertEqual(before["joined"], t["joined"])
            self.assertEqual(t["rankEligible"], "False")
            self.assertEqual(t["separate_reserved"], t["wounded_reserved"])
            for arm in ("separate_", "wounded_"):
                self.assertEqual(
                    int(before["spentMage"])
                    + sum(
                        int(t[arm + k])
                        for k in ("magic", "reserved", "shield", "leftMageSlots")
                    ),
                    7,
                )
                self.assertEqual(
                    int(before["spentCare"])
                    + 1
                    + sum(int(t[arm + k]) for k in ("pre", "leftHealingSlots")),
                    7,
                )
                self.assertLessEqual(
                    int(t[arm + "windUsed"]) + int(before["windSpent"]), 3
                )
                self.assertLessEqual(
                    int(t[arm + "surgeUsed"]) + int(before["surgeSpent"]), 1
                )
                self.assertEqual(int(t[arm + "victory"]) + int(t[arm + "open"]), 1)
                if before["complete"] == "0":
                    self.assertLessEqual(int(t[arm + "zero"]) + int(t[arm + "dead"]), 2)

    def test_incomplete_and_unbound(self):
        for seed in case.after.SEEDS:
            first, token = case.approach(seed, "ranged")
            if not token:
                continue
            break
        self.assertTrue(token)
        self.assertTrue(first["asleep"])
        with self.assertRaises(ValueError):
            token.check(seed + 1, token.order)
        with self.assertRaises(ValueError):
            replace(token, mage=(4, 3)).check(seed, token.order)
        with self.assertRaises(ValueError):
            case.after.run(
                seed + 1, "square", 1, "waiting", {"square": {}}, entry=token
            )
        with self.assertRaises(ValueError):
            case.approach(seed, "automatic")
        with self.assertRaises(RangeConflict):
            case.after.audit("square", ((1, 9), (2, 9), ()), [(1, 9), (5, 9)])

    def test_actual_care(self):
        params = {
            "safe": True,
            "available": True,
            "closed": True,
            "helped": False,
            "command": True,
            "seconds": 60,
        }
        p = escort.measure(1800, **params)
        self.assertEqual((p.low, p.high), (F(1, 2), F(3, 4)))
        self.assertIsNone(escort.measure(3540, **params))
        for k in ("safe", "closed", "available", "command"):
            self.assertIsNone(escort.measure(1800, **(params | {k: False})))
        self.assertEqual(
            escort.measure(1800, **(params | {"helped": True})).low, F(3, 4)
        )
        for row in data(escort.PUBLIC / "transfer.csv"):
            self.assertEqual(row["rankEligible"], "False")
            self.assertEqual(int(row["full"]) + int(row["short"]), int(row["eligible"]))
            if row["window"] in ("blocked", "late", "noPromise"):
                self.assertEqual(row["delivered"], "0")
                self.assertEqual(row["separateReturnCount"], "0")
            for k in ("wounded", "separate"):
                self.assertLessEqual(
                    F(row[k + "MedicalLow"]), F(row[k + "SamePlanHigh"])
                )
                self.assertLessEqual(F(row[k + "AfterWin"]), F(row["eligible"]))
