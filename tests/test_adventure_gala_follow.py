import unittest
from copy import deepcopy
from fractions import Fraction as F

from strength.adventure import gala_follow as follow
from strength.adventure.captive_report import data


class Repeated(unittest.TestCase):
    def test_matching(self):
        self.assertEqual(follow.verify(), {"primary": "square", "quarantined": {}})
        history = data(follow.PUBLIC / "branches.csv")
        net = data(follow.PUBLIC / "net.csv")
        self.assertTrue(
            all(r["confirmed"] == "0" for r in net if r["role"].startswith("skip"))
        )
        self.assertEqual(len(net), 240)
        for grid, frm, safe in (("square", 1374, 1528), ("alternating", 1359, 1644)):
            total = [
                r
                for r in history
                if r["grid"] == grid and r["case"] == r["arm"] == "all"
            ]
            self.assertEqual(
                [
                    sum(int(r[k]) for r in total)
                    for k in ("n", "fromShout", "whenShout", "handoff", "clear")
                ],
                [3584, 1984, frm, 2336, safe],
            )
            self.assertEqual(sum(int(r["sameSecond"]) for r in total), 952)
            self.assertTrue(
                all(
                    int(r["openings"]) == (8 if r["batch"] == "all" else 4)
                    and int(r["perOpening"]) == 8
                    for r in net
                )
            )

    def test_incomplete_outcomes(self):
        award = {
            "rankEligible": False,
            "handoff": 75,
            "free": None,
            "event": "received",
            "total": None,
        }
        self.assertEqual(follow.leaf({"award": award}), (F(3, 4), F(1)))
        self.assertEqual(
            follow.leaf({"award": award | {"handoff": None, "event": None}}), (0, 1)
        )
        with self.assertRaises(ValueError):
            follow.leaf({"award": award | {"event": None}})
        with self.assertRaises(ValueError):
            follow.leaf({"award": award | {"total": 75}})

    def test_equivalence_on_same_turn(self):
        from strength.adventure import gala_continuation as tail

        x = next(iter(tail.variants(1)))
        _, _, _, prev, original, _, _, next_case, _ = x
        base = follow.earlier()[tail.guest.tag(prev), follow.digest(original)] | {
            "q": original
        }
        fork = deepcopy(base)
        fork["q"] = next_case
        follow.equality(base, fork)
        for k in ("wrong", "early", "late"):
            t = deepcopy(fork)
            if k == "wrong":
                t["q"]["expedition"]["prep"]["at"] += 6
            if k == "early":
                t["gift"]["spent"] = [tail.TURN - 1, "bonus"]
            if k == "late":
                t["storage"]["response"]["journal"][0]["at"] += 1
            with self.assertRaises(ValueError):
                follow.equality(base, t)
