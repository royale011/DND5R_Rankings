"""Preserve true choices and spell payments when testing the mountain patrol."""

import unittest
from fractions import Fraction as Q

from strength.adventure import choice_cohorts as feats
from strength.adventure import omission_report as omit
from strength.adventure import wildfire_report as trial
from strength.adventure.captive_report import data


class Realization(unittest.TestCase):
    def test_mass_only_contrast(self):
        a = feats.mix({0: (0, Q(3, 4)), 1: (1, Q(1, 4))}, {0: 200, 1: 260})
        b = feats.mix({0: (0, Q(1, 2)), 1: (1, Q(1, 2))}, {0: 200, 1: 260})
        q = feats.contrast(a, b)
        self.assertEqual(q["net"], "15")
        self.assertEqual(q["matched"], "0")
        self.assertEqual(q["fromWeights"], "15")
        c = feats.mix({0: (0, Q(1))}, {0: 200})
        self.assertEqual(feats.contrast(c, b)["matched"], "")
        with self.assertRaises(ValueError):
            feats.mix({0: (1, Q(1))}, {})

    def test_opportunity_and_competing_choices(self):
        self.assertEqual(omit.verify(), 195624)
        self.assertEqual(feats.verify(), 660)
        cases = {
            q["identity"]: q
            for q in data(feats.PUBLIC / "change.csv")
            if q["batch"] == "all" and q["grid"] == "square"
        }
        self.assertEqual(len(cases), 110)
        f = cases[feats.WILD]
        self.assertAlmostEqual(float(Q(f["baseShare"])), 0.38)
        self.assertAlmostEqual(float(Q(f["ownShare"])), 0.4256)
        self.assertAlmostEqual(float(Q(f["matched"])), 0.0)
        self.assertAlmostEqual(float(Q(f["fromWeights"])), 1.53)
        for row in data(omit.PUBLIC / "groups.csv"):
            if row["identity"].startswith("Sorcerer/") and row["arm"] in (
                "both",
                "first",
            ):
                self.assertEqual(int(row["net"]), 0)

    def test_a_short_preparation_does_not_automatically_last_the_day(self):
        plan = trial.study
        self.assertEqual(plan.travel("fork")[0][2:], (594, 675))
        self.assertEqual(plan.travel("near")[1][2:], (264, 300))
        self.assertEqual(plan.staging("expired")["duration"], 0)
        self.assertEqual(plan.staging("early-fast")["duration"], 6)
        self.assertEqual(plan.staging("second-use")["remaining"], 1)
        for k, v in (("clock", 1), ("actions", 0), ("extra", 1), ("trigger", 1)):
            fake = plan.staging("expired")
            fake[k] = v
            with self.assertRaises(ValueError):
                trial.wallet("expired", [fake[n] for n in plan.COLUMNS])

    def test_old_and_new_evidence(self):
        self.assertEqual(trial.verify(), 36608)
        groups = data(trial.PUBLIC / "outcomes.csv")
        for grid in ("square", "alternating"):
            for batch in ("a", "b", "all"):
                q = {
                    v["arm"]: v
                    for v in groups
                    if v["grid"] == grid and v["batch"] == batch
                }
                self.assertEqual(q["plain"]["net"], q["expired"]["net"])
                self.assertEqual(q["second-use"]["net"], q["both"]["net"])
                self.assertGreater(Q(q["both"]["matched"]), 0)
                self.assertEqual(
                    Q(q["both"]["net"]),
                    Q(q["both"]["matched"]) + Q(q["both"]["fromWeights"]),
                )
                if grid == "square" and batch == "all":
                    self.assertAlmostEqual(float(Q(q["both"]["matched"])), 30.87)
