"""Same build first, plus transparent comparisons across the two uses of a reaction."""

import unittest
from collections import Counter

from strength.adventure import oath_report as report
from strength.adventure import oath_road as play
from strength.adventure import road_coverage as scan
from strength.adventure.captive_report import data


class Spellguard(unittest.TestCase):
    def test_hand_condition_does_not_spend_a_reaction(self):
        for arm in (
            "shield",
            "counter",
            "stow",
            "sword",
            "leave",
            "matched",
            "neither",
        ):
            self.assertEqual(play.permission(arm, True), (False, False))
        self.assertEqual(play.permission("stow", False), (True, True))
        self.assertEqual(play.permission("counter", False), (False, True))
        self.assertEqual(play.permission("shield", False), (True, False))
        self.assertEqual(play.permission("matched", False), (False, False))
        with self.assertRaises(ValueError):
            play.permission("unknown", False)

    def test_illegal_uses(self):
        for mode, k, n in (
            ("counter", "shield", 1),
            ("neither", "counter", 1),
            ("stow", "throw", 7),
            ("matched", "recovered", 1),
            ("sword", "lost", 2),
            ("stow", "reaction", 1),
        ):
            t = [n if j == k else 0 for j in play.COLUMNS]
            with self.assertRaises(ValueError):
                report.check(mode, t)

    def test_match_grows_before_assessing_the_oath(self):
        self.assertEqual(report.verify(), 11440)
        pairs = data(report.PUBLIC / "pairs.csv")
        for g in ("square", "alternating"):
            rows = {
                r["arm"]: r
                for r in data(report.PUBLIC / "groups.csv")
                if r["batch"] == "all" and r["grid"] == g
            }
            self.assertEqual({r["mispaired"] for r in rows.values()}, {"103"})
            self.assertEqual(rows["matched"]["first"], rows["neither"]["first"])
            self.assertGreater(int(rows["stow"]["first"]), int(rows["sword"]["first"]))
            self.assertLess(int(rows["stow"]["saved"]), int(rows["sword"]["saved"]))
            for l, h in report.PAIRS:
                flows = {
                    x["path"]: x
                    for x in pairs
                    if (x["left"], x["right"], x["grid"]) == (l, h, g)
                }
                whole = flows.pop("all")
                self.assertEqual(sum(int(u["n"]) for u in flows.values()), 572)
                for k in report.TRACK:
                    delta = int(rows[h][k]) - int(rows[l][k])
                    self.assertEqual(
                        int(whole[k + "Plus"]) - int(whole[k + "Minus"]), delta
                    )
                    self.assertEqual(
                        sum(
                            int(x[k + "Plus"]) - int(x[k + "Minus"])
                            for x in flows.values()
                        ),
                        delta,
                    )
            self.assertTrue(
                all(int(x["low12"]) < 0 < int(x["high12"]) for x in rows.values())
            )

    def test_coincident_results_are_not_evidence_of_complete_coverage(self):
        self.assertEqual(scan.report(), 44281)
        pairs = data(scan.PUBLIC / "paired.csv.gz")
        matched = [x for x in pairs if x["batch"] == "all" and x["facts"] == "0"]
        self.assertEqual(
            Counter(v["grid"] for v in matched), {"square": 99, "alternating": 94}
        )
        self.assertFalse(any(x["mechanics"] or int(x["different"]) for x in matched))
        holders = Counter()
        for x in data(scan.PUBLIC / "tools.csv.gz"):
            self.assertGreaterEqual(min(map(int, x["margin"].split())), 0)
            self.assertEqual(x["slot"] != x["bearer"], bool(int(x["loaned"])))
            if int(x["drawn"]):
                holders[x["reserve"]] += int(x["loaned"])
        self.assertEqual(dict(holders), {"100": 0, "500": 140, "1000": 480})
