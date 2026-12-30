import unittest
from collections import Counter

from strength.adventure import foundry_duel as case
from strength.adventure import foundry_wind as grid
from strength.adventure.captive_report import data


class Encounter(unittest.TestCase):
    def test_lines(self):
        self.assertEqual(grid.portion((0, 0), (1, 0), (1, 1)), 0.5)
        self.assertEqual(grid.portion((0, 0), (1, 0), (12, 0)), 0.5)
        self.assertEqual(grid.portion((0, 0), (1, 0), (1, 2)), 0)
        with self.assertRaises(ValueError):
            case.run(1, "square", 0, "waiting", {})

    def test_cohorts(self):
        review = case.build()
        self.assertFalse(review["grid"]["quarantined"])
        self.assertEqual(review["grid"]["primary"], "square")
        by = Counter()
        for t in data(case.PUBLIC / "totals.csv"):
            self.assertEqual(t["rankEligible"], "False")
            self.assertEqual(int(t["victory"]) + int(t["open"]), int(t["n"]))
            key = t["policy"], t["mode"], t["startHP"]
            for f in (
                "victory",
                "open",
                "enemyTurns",
                "dead",
                "zero",
                "shield",
                "magic",
                "released",
                "pre",
            ):
                by[key, f] += (1 if t["batch"] == "2" else -1) * int(t[f])
        self.assertEqual(set(by.values()), {0})

    def test_resources_and_correlation(self):
        seen = set()
        for t in data(case.PUBLIC / "turns.csv.gz"):
            k = t["mode"], t["policy"], t["seed"]
            self.assertNotIn(k, seen)
            seen.add(k)
            self.assertEqual(t["rankEligible"], "False")
            for field in ("reserved", "pre", "beforeHP", "secondsBefore"):
                self.assertEqual(t["low_" + field], t["full_" + field])
            tired = t["policy"] in (
                "tired",
                "readyTired",
                "preHeal",
                "spread",
                "reserve",
                "guarded",
            )
            for prefix in ("low_", "full_"):
                self.assertEqual(
                    1 if tired else 5,
                    sum(
                        int(t[prefix + s])
                        for s in ("magic", "shield", "leftMageSlots", "reserved")
                    ),
                )
                self.assertEqual(
                    6, sum(int(t[prefix + s]) for s in ("pre", "leftHealingSlots"))
                )
                if t["policy"] in (
                    "normal",
                    "waiting",
                    "tired",
                    "readyTired",
                    "spread",
                    "preHeal",
                    "noCover",
                ):
                    self.assertEqual(t[prefix + "reserved"], "0")
                self.assertLessEqual(
                    int(t[prefix + "released"]), int(t[prefix + "reserved"])
                )
                self.assertLessEqual(int(t[prefix + "enemyTurns"]), 50)
                if t[prefix + "ready"] == "1":
                    self.assertEqual(t[prefix + "enemyTurns"], "0")
                    self.assertEqual(t[prefix + "victory"], "1")
        self.assertEqual(len(seen), 1024 * len(case.SCENES) * 2)
