import unittest
from fractions import Fraction as F
from itertools import product

from strength.adventure import kelp_cache as x
from strength.adventure.grid_policy import RangeConflict


class Kelp(unittest.TestCase):
    def test_contact(self):
        for mode in x.grid_policy.MODES:
            for j in range(10):
                for s in (-1, 0, 1):
                    x.geometry(mode, (j, s), x.reach(mode, j, s))
            self.assertRaises(RangeConflict, x.geometry, mode, (6, 0), (6, 35))
        self.assertRaises(ValueError, x.reach, "square", 10)

    def test_hand(self):
        params = {
            "paid": True,
            "range_ft": 30,
            "visible": True,
            "key": True,
            "weight": 1,
            "known_operation": True,
        }
        history = x.magic(**params)
        self.assertEqual(len(history), 12)
        self.assertEqual(history[9], "replace-empty-hand")
        self.assertEqual(len(x.magic(**params, open_chest=True)), 8)
        for changes in (
            {"key": False},
            {"free": False},
            {"weight": 11},
            {"weight": None},
            {"visible": False},
            {"range_ft": 35},
            {"known_operation": False},
            {"paid": False},
            {"lid": False},
        ):
            self.assertFalse(x.magic(**(params | changes)))

    def test_gate_before_opening(self):
        # 3 cells, Dash to the chest, check at the next turn. After three
        # separate saves, two failed checks already trigger a retreat.
        cold = x.solve(3, "key", False)
        warm = x.solve(3, "key", True)
        self.assertEqual(warm["four"], 1)
        self.assertEqual(
            cold["four"],
            F(13, 20) ** 3
            + F(7, 20) * sum(F(13, 20) ** n * F(11, 20) ** (2 - n) for n in range(3)),
        )
        self.assertEqual(cold["unlocked"], 1)
        self.assertEqual(
            cold["four"]
            + cold["open2"]
            + cold["open3"]
            + cold["open1"]
            + cold["open0"],
            1,
        )
        self.assertEqual(warm["tired"], 1 - F(13, 20) ** 2)
        self.assertEqual(x.solve(1, "tools", True, tries=1)["four"], F(11, 20))

    def test_continuation(self):
        for n, method, hand in product(
            range(1, 7), ("tools", "key", "force"), (False, True)
        ):
            z = x.solve(n, method, hand)
            self.assertEqual(z["four"] + z["short"] + z["dead"] + z["unresolved"], 1)
            a = x.relief(n, method, hand)
            self.assertEqual(a["second"], z["short"])
            self.assertGreaterEqual(a["netFour"], a["once"])
        self.assertEqual(x.relief(3, "key", False)["netFour"], 1)
        self.assertLess(x.relief(6, "key", False)["netFour"], 1)
        self.assertRaises(ValueError, x.solve, 6, "tools", True, bank=1)
        self.assertRaises(ValueError, x.solve, 6, "invented", True)

    def test_sources(self):
        x.review()
        h = x.cure.registry.data(x.PUBLIC / "cards.csv")
        self.assertEqual({v["perception"] for v in h}, {"13", "15"})
        self.assertEqual(sum(v["acquired"] == "True" for v in h), 2)


if __name__ == "__main__":
    unittest.main()
