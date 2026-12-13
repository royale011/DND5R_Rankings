import unittest
from fractions import Fraction as F

from strength.adventure.marginal import contrast, partition


class MarginalTests(unittest.TestCase):
    def test_mixed(self):
        before = [(2, 0, F(1, 2)), (4, F(1, 4), 1)]
        after = [(4, 1, 1), (2, 0, 0)]
        self.assertEqual(
            contrast(iter(before), iter(after)),
            {
                "n": 2,
                "up": 0,
                "down": 0,
                "tie": 0,
                "open": 2,
                "low": F(-1, 4),
                "high": F(3, 8),
            },
        )
        self.assertEqual(contrast([(0, 0, 0)], [(0, 0, 0)])["tie"], 1)
        self.assertEqual(contrast([(0, 0, F(1, 3))], [(0, F(1, 2), 1)])["up"], 1)

    def test_decompose(self):
        fixed = lambda n: [(1, F(n, 100), F(n, 100))]
        out = partition(*map(fixed, (80, 60, 85, 75)))
        self.assertEqual(out["own"]["low"], F(1, 20))
        self.assertEqual(out["ref"]["low"], F(3, 20))
        self.assertEqual(out["first"]["low"], F(1, 5))
        self.assertEqual(out["second"]["low"], F(1, 10))
        self.assertEqual(out["change"]["low"], -F(1, 10))
        self.assertEqual(out["change"]["down"], 1)
        self.assertEqual(partition(*[[(0, 0, 1)]] * 4)["change"]["high"], 2)
        self.assertEqual(partition(*map(fixed, (0, 100, 100, 0)))["change"]["low"], 2)

    def test_bad(self):
        good = [(0, 0, 1)]
        for bad in (
            [],
            good * 2,
            [(-1, 0, 1)],
            [(2**32, 0, 1)],
            [(False, 0, 1)],
            [(F(0), 0, 1)],
            {(0, 0, 1): 1},
            [(0, 1, 0)],
            [(0, 0.0, 1)],
            [(0, 0, 2)],
            [(0, -1, 0)],
            [(0, True, 1)],
            [(0,)],
            [(2, 0, 1)],
            "x",
            None,
            {0: (0, 1)},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                partition(good, good, good, bad)

    def test_all_interval_extremes(self):
        from itertools import product

        possible = ((0, 0), (0, 1), (1, 1))
        for rows in product(possible, repeat=4):
            report = partition(*([(7, lo, hi)] for lo, hi in rows))["change"]
            effects = [(c - d) - (a - b) for a, b, c, d in product(*rows)]
            self.assertEqual(
                (report["low"], report["high"]), (min(effects), max(effects))
            )
            self.assertEqual(sum(report[k] for k in ("up", "down", "open", "tie")), 1)
