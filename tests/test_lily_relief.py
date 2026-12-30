import unittest
from collections import Counter
from fractions import Fraction as F

from strength.adventure import lily_relief as clocks
from strength.adventure.captive_report import data


class TowerWave(unittest.TestCase):
    def test_both_metrics(self):
        clocks.verify()
        seen = {}
        for r in data(clocks.PUBLIC / "panel.csv.gz"):
            self.assertEqual(r["rankEligible"], "False")
            key = r["identity"], r["variant"], int(r["wave"]), r["tactic"]
            line = {k: int(r[k]) for k in (*clocks.prior.FIELDS, *clocks.scene.EXTRA)}
            wave = seen.setdefault(r["mode"], {})
            self.assertNotIn(key, wave)
            wave[key] = line
            for p in ("lost", "equal"):
                self.assertTrue(
                    F(r[p + "ShrineLow"]) <= F(r[p + "Diff"]) <= F(r[p + "ShrineHigh"])
                )
            clocks.validate_run(r["mode"], (r["identity"], r["wave"], key[-1]), line)
        self.assertEqual(set(seen["square"]), set(seen["alternating"]))
        for k, q in seen["square"].items():
            if k[3] in clocks.SAME:
                self.assertEqual(q, seen["alternating"][k])
            if k[3] in clocks.EARLY:
                self.assertEqual(q["attempts"], q["entered"])
                self.assertEqual(q["attempts"], q["pre"] + q["wound"])
                self.assertEqual(q["pre"], seen["alternating"][k]["pre"])
            elif not k[2]:
                z = Counter(seen["square"][k[0], k[1], 1, k[3]])
                z.update(seen["square"][k[0], k[1], 2, k[3]])
                self.assertEqual(z, q)

    def test_compare_all_factors(self):
        keys = set()
        for row in data(clocks.PUBLIC / "changes.csv.gz"):
            self.assertEqual(
                F(row["change"]) - F(row["referenceChange"]), F(row["netChange"])
            )
            keys.add(row["scope"])
        self.assertEqual(len(keys), 56)
