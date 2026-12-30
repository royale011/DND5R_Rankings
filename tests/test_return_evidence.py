"""Reconstruct the 1A conclusions offline, including the two different d4 windows."""

import unittest
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory

from strength import return_view
from strength.adventure import return_edges
from strength.adventure import return_report as report
from strength.adventure import return_summary as stats
from strength.adventure import return_verify as audit
from strength.adventure.chapter_trials import save
from strength.adventure.replay_csv import csv_bytes
from strength.adventure.cordon_grants import roll
from strength.adventure.grid_policy import RangeConflict


class ReturnMechanics(unittest.TestCase):
    def test_independent_panels(self):
        old, new = (set(stats.trials(src)) for src in ("old", "fresh"))
        self.assertEqual(len(old), 512)
        self.assertEqual(len(new), 512)
        self.assertFalse(old & new)
        a = stats.panels("fresh")
        self.assertEqual(
            Counter(stats.start.panel(i) for i in new), {"A": 256, "B": 256}
        )
        self.assertEqual({i for i in new if stats.start.panel(i) == "A"}, set(a["A"]))
        with self.assertRaises(ValueError):
            stats.start.panel(next(iter(old)))

    def test_shared_damage_separate_saves(self):
        q = {"seed": 121, "edgeRule": "slope"}
        faces = [roll(121, 6, "west", "rock", "cleric", j) for j in range(2)]
        e = {
            "shape": "slope",
            "id": "cleric",
            "snake": 0,
            "rolled": faces,
            "harm": sum(faces),
            "before": [[10, 6], [9, 6], [11, 6], [6, 5]],
            "passed": ["rogue"],
            "people": [],
            "kind": "collapse",
        }
        for name in ("wizard", "cleric"):
            die = roll(121, 20, "west", "rubble-save", name)
            e["people"].append(
                {
                    "id": name,
                    "roll": die,
                    "mod": 0,
                    "save": die,
                    "damage": sum(faces) // (1 if die < 10 else 2),
                }
            )
        audit.fall(q, e)
        x = {"west": {"log": [e]}, "q": q}
        self.assertEqual([t for t, _ in return_edges.calls(x)], ["solo", "outer"])
        with self.assertRaises(RangeConflict):
            audit.fall(q, dict(e, people=e["people"][:1]))
        with self.assertRaises(ValueError):
            audit.fall(q, dict(e, harm=sum(faces) + 1))
        with self.assertRaises(RangeConflict):
            audit.distance("square", [[6, 5], [9, 6]])

    def test_forbid_dual_unregistered_trigger(self):
        extra = {
            "method": "more",
            "origin": "p",
            "second": 1,
            "forced": 1,
            "oldFace": 2,
        }
        with self.assertRaisesRegex(ValueError, "nested"):
            stats.roots([extra])
        with self.assertRaisesRegex(ValueError, "orphan"):
            stats.roots([dict(extra, oldFace=0)])


class ReturnData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = report.public()
        cls.rows = report.load_table("records")
        cls.spells = report.load_table("spells")
        cls.edges = report.load_table("boundary_plays")

    def test_whole_rebuild(self):
        outputs = report.reduce(self.rows, self.spells, self.edges)
        self.assertEqual(set(outputs), report.NAMES - {"flood"})
        with TemporaryDirectory() as tmp:
            for name, values in outputs.items():
                if name in ("records", "spells", "boundary_plays"):
                    continue
                save(Path(tmp), name, values, compress=name in report.COMPRESSED)
                self.assertEqual(
                    csv_bytes(report.csv(Path(tmp), name)),
                    csv_bytes(report.csv(report.PUBLIC, name)),
                    name,
                )
        self.assertEqual(return_view.PAGE.read_bytes(), return_view.render())

    def test_actual_flood_receipts(self):
        records = {x["receipt"]: x for x in self.rows + self.spells}
        rescue = report.load_table("flood")
        self.assertEqual(len(rescue), 5)
        for x in rescue:
            self.assertNotEqual(x["parent"], x["receipt"])
            y = records[x["receipt"]]
            self.assertEqual(
                (y["westClear"], y["life"], y["cargo"], y["hostage"]),
                ("1", "VVVV", "1", "0"),
            )
            self.assertEqual(x["carrier"], "warlock")
            self.assertEqual(x["patient"], "rogue")
            self.assertEqual(x["upper"], "wizard+cleric")
            self.assertEqual(x["beforeCargo"], x["cargo"])
            self.assertEqual(x["grid"], "alternating")

    def test_every_route_preserves_weight(self):
        self.assertFalse(self.meta["scoresWritten"] or self.meta["rankEligible"])
        self.assertEqual(self.meta["primary"], "square")
        self.assertFalse(any(t["quarantined"] for t in self.meta["geometry"].values()))
        merged = stats.roots(self.rows)
        self.assertEqual(sum(k[0] == "standard" for k in merged), 8192)
        added = [
            g
            for (k, _), g in merged.items()
            if k == "standard" and len(g) == 4 and g[1]["second"] == "1"
        ]
        self.assertEqual(len(added), 12)
        self.assertTrue(
            all(sum(int(r["forced"]) for r in g.values()) == 3 for g in added)
        )
        # Removing a second-visit branch alone must also invalidate any later
        # counterfactual that depended on it. Then isolate the die audit.
        parents = {
            x["parent"] for x in self.rows if x["method"] in stats.follow.POLICIES
        }
        omitted = next(
            x for x in self.rows if x["method"] == "more" and x["receipt"] in parents
        )
        reduced = [x for x in self.rows if x is not omitted]
        with self.assertRaisesRegex(ValueError, "dangling control"):
            stats.roots(reduced)
        with self.assertRaisesRegex(ValueError, "partial investigation"):
            stats.roots([x for x in reduced if x["parent"] != omitted["receipt"]])

    def test_no_credit_for_lost_wagon(self):
        survivors = [r for r in self.rows if r["method"] == "loss"]
        self.assertEqual(len(survivors), 296)
        for r in survivors:
            self.assertEqual((r["life"], r["cargo"], r["hostage"]), ("VVVV", "0", "0"))
            self.assertGreaterEqual(int(r["street"]) - int(r["recovered"]), 14400)
        for r in self.rows:
            if r["method"] == "appointments":
                self.assertEqual(r["alone"], "86400")
                self.assertFalse(r["muster"])

    def test_road_contributions_and_costs(self):
        roads = report.load_table("roads")
        for summary in report.load_table("summary"):
            if summary["method"] != "standard" or summary["panel"] != "all":
                continue
            group = [
                x
                for x in roads
                if all(x[t] == summary[t] for t in ("source", "grid", "level"))
            ]
            self.assertEqual(sum(int(r["n"]) for r in group), 512)
            self.assertEqual(sum(F(r["share"]) for r in group), F(summary["gap"]))
            self.assertEqual(
                sum(F(r["full_village"]) - F(r["ref_village"]) for r in group),
                F(summary["full_village"]) - F(summary["ref_village"]),
            )
        self.assertTrue(
            all(int(x["missiles"]) == 0 for x in self.spells if x["method"] == "hold")
        )
        self.assertTrue(
            any(int(x["held"]) > 0 for x in self.spells if x["method"] == "adaptive")
        )
        for item in report.load_table("strategy"):
            self.assertEqual(
                F(item["delta"]), F(item["pairedChange"]) + F(item["otherChange"])
            )
            self.assertEqual(F(item["holdGap"]) - F(item["spendGap"]), F(item["delta"]))


if __name__ == "__main__":
    unittest.main()
