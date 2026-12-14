"""Independent domains are a comparison requirement, not a mission result."""

import csv
import unittest
from collections import Counter

from strength.adventure import draw_controls as controls
from strength.adventure import draw_cove_report as cove
from strength.adventure import draw_inventory as inventory
from strength.adventure import draw_report as report
from strength.adventure import grid_policy
from strength.adventure import street_report as street


def read(root, name):
    with (root / (name + ".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def counts(rows, **filters):
    result = Counter()
    for r in rows:
        if all(r[k] == v for k, v in filters.items()):
            result.update({k: int(x) for k, x in r.items() if x.isdecimal()})
    return result


class Draws(unittest.TestCase):
    def test_seals_geometry_and_roster(self):
        meta = report.verify()
        self.assertFalse(meta["rankEligible"])
        for day, n, old in [("4A", 2048, 192), ("2A", 1024, 128)]:
            data = meta["days"][day]
            self.assertEqual((data["runs"], data["prior"]), (n, old))
            self.assertEqual(data["decision"], {"primary": "square", "quarantined": {}})
            for k in grid_policy.MODES:
                self.assertTrue(all(v > 0 for v in data["measurements"][k]))
        self.assertEqual(meta["watch"], {"shared": 37, "separate": 0})
        entries = read(report.PUBLIC, "inventory")
        self.assertEqual(len(entries), 23)
        self.assertEqual({x["day"] for x in entries}, set(inventory.BINDINGS))
        self.assertEqual(len({x["day"].split(".")[0] for x in entries}), 20)
        self.assertEqual(
            [r["day"] for r in entries if not int(r["multipleSites"])], ["4C"]
        )

    def test_unchanged_unused_roll_in_both_grids(self):
        for kind, tags in [
            (
                "checks",
                (
                    "changedTape",
                    "changedCrew",
                    "changedDeaths",
                    "changedGoals",
                    "changedSafe",
                    "shifted",
                ),
            ),
            ("roles", ("changedAny", "shifted", "changedGoalNet", "changedDeathNet")),
        ]:
            rows = read(report.PUBLIC, kind)
            for day in ("2A", "4A"):
                for mode in grid_policy.MODES:
                    old = counts(rows, day=day, mode=mode, arm="shared")
                    new = counts(rows, day=day, mode=mode, arm="separate")
                    self.assertTrue(old["shifted"] > 0)
                    self.assertTrue(
                        old["changedGoals" if kind == "checks" else "changedGoalNet"]
                        > 0
                    )
                    self.assertTrue(
                        new["namedPairs" if kind == "checks" else "named"] > 0
                    )
                    self.assertFalse(any(new[k] for k in tags))

    def test_reject_extra_draw_and_corrupt_sample(self):
        row = {"day": "2A", "seed": 1}
        key = ["turn", 1, 19, 0, "action", "slot", "subject", "work", 0]
        with self.assertRaises(ValueError):
            report.verify_words(row, "separate", [[key, [0]]])
        with self.assertRaises(ValueError):
            report.verify_words(row, "shared", [[key, [1]], [key, [2]]])
        with self.assertRaises(ValueError):
            report.verify_words(row, "shift", [[key, [1]]])

    def test_real_world_checks(self):
        rows = read(report.PUBLIC, "social")
        self.assertEqual(len(rows), 128)
        raw = counts(rows, method="shared")
        isolated = counts(rows, method="separate")
        self.assertEqual(
            [
                raw[k]
                for k in (
                    "atLeastOneMemory",
                    "appealOutcome",
                    "tradeWizard",
                    "tradeBard",
                )
            ],
            [37, 19, 20, 0],
        )
        self.assertFalse(any(v for k, v in isolated.items() if k != "seed"))
        self.assertEqual(controls.die("2C", 37754101, ["fog", "Hwang Jung-Soon"]), 10)

    def test_entire_batch_fallback(self):
        rows = {m: {k: None for k in range(4)} for m in grid_policy.MODES}
        called = []

        def check(mode, k, _):
            called.append((mode, k))
            grid_policy.consistent(mode != "square" or k != 2, "contradictory cost")

        chosen = grid_policy.choose(rows, check)
        self.assertEqual(chosen["primary"], "alternating")
        self.assertEqual(len(called), 8)
        with self.assertRaises(grid_policy.RangeConflict):
            grid_policy.choose(
                rows, lambda m, k, r: grid_policy.consistent(k != 1, "shared issue")
            )
        with self.assertRaises(ValueError):
            grid_policy.choose(
                rows, lambda m, k, r: report.require(False, "bad evidence")
            )

    def test_rescue_is_a_real_journey(self):
        meta = street.verify()
        self.assertEqual(meta["runs"], 328)
        self.assertEqual(meta["grid"]["primary"], "square")
        rows = read(street.PUBLIC, "returns")
        self.assertEqual(
            sorted(int(r["arrived"]) for r in rows if r["load"] == "party"), [174, 201]
        )
        self.assertEqual(
            {(r["load"], r["arrived"]) for r in rows if r["target"] == "civil-1"},
            {("100", "279"), ("150", "387")},
        )
        self.assertFalse(
            any(r["target"].startswith("civil-") and r["load"] == "250" for r in rows)
        )
        for r in rows:
            self.assertLess(int(r["at"]), int(r["raised"]))
            self.assertLess(int(r["raised"]), int(r["arrived"]))

    def test_cove_uses_the_whole_cohort(self):
        meta = cove.verify()
        self.assertEqual(meta["current"]["episodes"], 2048)
        self.assertEqual(meta["current"]["combat"], 1024)
        self.assertEqual(meta["decision"]["primary"], "square")
        self.assertEqual(meta["prior"]["conflicts"], 2)
        self.assertFalse(meta["current"].get("conflicts"))
        self.assertFalse(meta["split"].get("conflicts"))
        self.assertEqual({r["seed"] for r in read(cove.PUBLIC, "drift")}, {"12104110"})
