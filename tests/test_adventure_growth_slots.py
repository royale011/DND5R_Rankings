"""Neither the parent nor the subject gets free votes from extra hands."""

import unittest
from itertools import product

from strength.adventure import growth_report as review
from strength.adventure import growth_slots as slots
from strength.adventure.captive_report import data


class Weights(unittest.TestCase):
    def test_marginals_and_existing_agreements(self):
        unit = slots.MASS // 10
        sets = [
            [(letter, n * unit) for letter, n in zip(seq, sizes, strict=True)]
            for seq, sizes in (
                ("abc", (1, 3, 6)),
                ("cba", (6, 3, 1)),
                ("aaab", (1, 1, 4, 4)),
                ("c", (10,)),
                ("ab", (5, 5)),
                ("xy", (2, 8)),
            )
        ]
        for a, b in product(sets, sets):
            plans = slots.transport(a, b)
            xs, ys = [], []
            for i in range(10):
                for off in (1, unit):
                    draw = i * unit + off
                    h, k, other, same = slots.assign(plans, draw)
                    self.assertEqual(same, a[h][0] == b[k][0])
                    self.assertTrue(
                        sum(m for _, m in b[:k])
                        < other
                        <= sum(m for _, m in b[: k + 1])
                    )
                    default = next(
                        j
                        for j in range(len(b))
                        if draw <= sum(m for _, m in b[: j + 1])
                    )
                    if a[h][0] == b[default][0]:
                        self.assertEqual(other, draw)
                    xs.append(h)
                    ys.append(k)
            self.assertEqual(
                [xs.count(i) * unit // 2 for i in range(len(a))], [n for _, n in a]
            )
            self.assertEqual(
                [ys.count(i) * unit // 2 for i in range(len(b))], [n for _, n in b]
            )

    def test_no_rounding_or_silent_reweight(self):
        for w in (
            [],
            [("a", slots.MASS - 1)],
            [("a", 0), ("b", slots.MASS)],
            [("a", float(slots.MASS))],
        ):
            with self.assertRaises(ValueError):
                slots.matched(w)
        for x in (0, 1.0, True, slots.MASS + 1):
            with self.assertRaises(ValueError):
                slots.assign([(0, 0, slots.MASS, 0, 0, True)], x)

    def test_exact_replay(self):
        self.assertEqual(review.verify(), 254 * 6)
        rows = data(review.PUBLIC / "comparison.csv.gz")
        self.assertEqual(len(rows), 439 * 6)
        full = [r for r in rows if r["batch"] == "all" and r["grid"] == "square"]
        self.assertEqual(sum(int(t["maxMatched"]) == slots.MASS for t in full), 400)
        self.assertEqual(sum(t["maxMatched"] == "0" for t in full), 3)
        self.assertEqual(sum(bool(t["exactNet"]) for t in full), 46)
        self.assertTrue(all(t["rankEligible"] == "False" for t in rows))
        sample = next(
            x
            for x in full
            if x["identity"] == "Paladin/Oath of the Spellguard/XUA2026MysticSubclasses"
        )
        self.assertEqual(
            [int(sample[k]) for k in ("redrawn", "oldNet", "pairedNet")],
            [103, 251, 234],
        )
        for row in data(review.PUBLIC / "integrated.csv"):
            self.assertTrue(
                int(row["minimum"]) * slots.MASS
                <= int(row["exact"])
                <= int(row["maximum"]) * slots.MASS
            )
