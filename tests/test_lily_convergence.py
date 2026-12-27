import unittest
from collections import defaultdict
from fractions import Fraction as F

from strength.adventure import lily_convergence as study
from strength.adventure.captive_report import data


class Confirmation(unittest.TestCase):
    def test_repeated_parties(self):
        study.verify()
        groups = defaultdict(list)
        for t in data(study.PUBLIC / "blocks.csv.gz"):
            self.assertEqual(t["rankEligible"], "False")
            self.assertEqual(t["n"], "286")
            groups[t["seed"], t["plan"], t["mode"]].append(t)
        self.assertEqual(len(groups), 12)
        for t in data(study.PUBLIC / "checks.csv"):
            parts = groups[t["seed"], t["plan"], t["mode"]]
            sample = [g for g in parts if t["wave"] == "0" or g["wave"] == t["wave"]]
            self.assertEqual(len(sample) * 286, int(t["n"]))
            self.assertEqual(F(t["warlockNet"]) - F(t["divinerNet"]), F(t["lead"]))
            for k in ("lead", "warlockNet", "divinerNet"):
                self.assertEqual(sum(F(q[k]) for q in sample), len(sample) * F(t[k]))
            for k in ("Ref_rescue", "Future_freed", "Portent_freed", "Ref_groups"):
                self.assertEqual(sum(F(q[k]) for q in sample), F(t[k]))
            self.assertEqual(t["rankEligible"], "False")
