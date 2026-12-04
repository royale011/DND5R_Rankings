"""Regression checks for the matched public encounter revision (no full simulation archive needed)."""

import gzip
import json
from collections import Counter
from pathlib import Path
from statistics import mean
import unittest


class SceneRevisionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = (
            Path(__file__).resolve().parents[1] / "data/strength/corrections/scene-20261205/confirmed.json.gz"
        )
        cls.plan, cls.samples = json.loads(gzip.decompress(path.read_bytes()))

    def subset(self, name, task, levels=range(11, 21)):
        return [
            row
            for v in self.samples
            if v["task"][0] in levels and v["task"][1:] == [0, name, 0, ""]
            for row in v["rows"]
            if row[0]["task"] == task
        ]

    def test_complete_matched_confirmation(self):
        self.assertEqual(len(self.samples), 7302)
        self.assertCountEqual([tuple(x) for x in self.plan["tasks"]], [tuple(r["task"]) for r in self.samples])
        self.assertEqual(len(set(tuple(x) for x in self.plan["tasks"])), len(self.samples))
        for r in self.samples:
            self.assertEqual(r["n"], 512 if r["task"][1] else 2048)
            for job, prior, old, new, _, _, events in r["rows"]:
                self.assertNotEqual(job["train"], job["seed"])
                for a, b in zip(prior, old, strict=True):
                    self.assertAlmostEqual(a, b, places=8)
                if job["task"] == 10:
                    costs = Counter(events)
                    paid = sum(v for k, v in costs.items() if k.startswith("Teleport/"))
                    self.assertAlmostEqual(paid, costs["onTarget"] + costs["similar"] + costs["offTarget"], places=9)
                    self.assertLessEqual(paid, r["n"])
                    self.assertLessEqual(3 * costs["mishap"], costs["forcePerTraveller"])
                    self.assertLessEqual(costs["forcePerTraveller"], 30 * costs["mishap"])

    def test_independently_sampled_paid_arms(self):
        paired = [v for v in self.samples if "arms" in v]
        self.assertEqual(len(paired), 276)
        for rec in paired:
            self.assertAlmostEqual(sum(rec["shares"].values()), 1)
            rows = rec["rows"]
            for j, values in enumerate(rec["arms"]):
                actual = sum(w * values[k]["mean"][0] for k, w in rec["shares"].items())
                self.assertAlmostEqual(actual, rows[j % len(rows)][2 + j // len(rows)][0], places=10)

    def test_helm_ownership_and_reliability(self):
        def rate(k, levels):
            return mean(row[3][0] for row in self.subset(k, 10, levels))

        low = range(11, 14)
        high = range(14, 17)
        self.assertEqual(rate("Artificer", low), rate("Ref", low))
        self.assertGreater(rate("Artificer", high) - rate("Ref", high), 0.18)
        for key in ("Artificer", "Ref"):
            costs = sum((Counter(r[6]) for r in self.subset(key, 10)), Counter())
            self.assertAlmostEqual(costs["onTarget"] / costs["Teleport/helm"], 76 / 95, delta=0.02)
            self.assertGreater(costs["mishap"], 0)
            self.assertAlmostEqual(rate(key, range(11, 17)), costs["onTarget"] / (6 * 2 * 2048))

    def test_flash_costs_and_outcomes(self):
        a = self.subset("Artificer", 8)
        self.assertEqual(len(a), 12)
        for job, prior, old, new, _, _, cost in a:
            self.assertAlmostEqual((new[0] - old[0]) * 2048, cost["flash"])
        workshop = self.subset("Artificer", 18)
        self.assertEqual(len(workshop), 16)
        self.assertEqual(sum(r[6]["flash"] for r in workshop), 13376)
        for _, _, _, out, _, _, _ in workshop:
            self.assertAlmostEqual(out[0], 0.85 * out[1] + 0.15 * out[2])
        self.assertGreater(mean(r[3][0] - r[2][0] for r in workshop), 0.12)
        for row in self.subset("Ref", 18):
            self.assertEqual(row[2], row[3][:6])

    def test_same_cube_and_paid_storage(self):
        for key in ("Ref", "Artificer"):
            costs = sum((Counter(r[6]) for r in self.subset(key, 7)), Counter())
            self.assertGreater(costs["Wall of Force/cube"], 0)
            self.assertEqual(costs["Web/storage"] > 0, key == "Artificer")
