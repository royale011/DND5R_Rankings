import unittest
from collections import Counter
from dataclasses import replace
from fractions import Fraction as F
from itertools import pairwise, product

from strength.adventure import frost_response as fx
from strength.adventure import frost_survey as survey
from strength.adventure import spire_link as link
from strength.adventure import spire_store as store
from strength.adventure.captive_report import data

T = fx.Tools
W = fx.Window
mercy = T(55, focus=16, mercy=True, attacks=2)
wizard = T(door=True, maze=True)
cleric = T(word=True, touch=True, heal=True, ward=True)
aura = T(door=True, light=True)
none = T()


def paths(p, w, other=none):
    return {v.method for v in fx.methods(p, other, w)}


class Life(unittest.TestCase):
    def test_block(self):
        self.assertTrue(fx.blocked(60))
        self.assertFalse(fx.blocked(65))
        self.assertFalse(fx.blocked(55, present=False))
        self.assertEqual(fx.avert(22, 39, temp=17, ward=True), (1, 0, False))
        self.assertEqual(fx.avert(22, 39, temp=18, ward=True), (1, 0, True))
        self.assertEqual(fx.avert(22, 39), (0, 0, False))
        self.assertEqual(fx.consume(10, 8, 60), (10, 0))
        self.assertEqual(fx.consume(10, 8, 65), (10, 8))
        self.assertEqual(fx.death(20, 60), ("down", 1, 0))
        self.assertEqual(fx.death(20, 60, successes=2), ("stable", 0, 0))
        self.assertEqual(fx.death(20, 65), ("awake", 0, 0))
        self.assertEqual(fx.death(1, 30, failures=1)[0], "dead")
        self.assertEqual(fx.death(5, 30, bonus=5)[1], 1)

    def test_immediate(self):
        far = W(30, before_injured=False)
        self.assertEqual(paths(mercy, far), {"wind"})
        self.assertFalse(paths(replace(mercy, focus=1), far))
        self.assertFalse(paths(mercy, replace(far, consent=False)))
        self.assertEqual(paths(aura, far), {"door"})
        self.assertEqual(paths(T(door=True, lay=True), far), {"door"})
        self.assertFalse(paths(T(door=True, word=True), far))
        self.assertEqual(paths(T(door=True, word=True, gratis=True), far), {"door"})
        self.assertRaises(
            ValueError, fx.Response, "door", 105, ("slot/door", "slot/word")
        )
        self.assertFalse(paths(aura, replace(far, slowed=True)))
        self.assertFalse(paths(mercy, replace(far, slowed=True)))

    def test_second(self):
        self.assertFalse(paths(wizard, W(30, before_injured=False), cleric))
        self.assertEqual(paths(wizard, W(30), cleric), {"maze"})
        self.assertEqual(paths(wizard, W(30, slowed=True), cleric), {"maze"})
        self.assertEqual(paths(wizard, W(30, protected=True), cleric), {"maze", "door"})
        self.assertFalse(paths(T(door=True), W(30, protected=True), T(touch=True)))
        self.assertTrue(paths(T(door=True), W(30, protected=True), T(word=True)))
        self.assertTrue(paths(T(55, focus=1), W(30, protected=True), T(touch=True)))
        self.assertFalse(paths(T(55, focus=1), W(30), T(touch=True)))
        self.assertEqual(fx.clear_window(0), 1)
        for n in range(1, 4):
            q = sum(
                all(x + 4 < 20 for x in trial)
                for trial in product(range(1, 21), repeat=n)
            )
            self.assertEqual(fx.clear_window(n), F(q, 20**n))
        self.assertEqual(fx.clear_window(100), 0)
        self.assertEqual(fx.clear_window(1, concentration=False), 0)

    def test_grapple(self):
        self.assertFalse(paths(none, W(50)))
        self.assertEqual(paths(cleric, W(50)), {"drag"})
        self.assertFalse(paths(cleric, W(50, hand=False)))
        self.assertFalse(paths(cleric, W(50, used=5)))
        self.assertFalse(paths(cleric, W(50, slowed=True)))
        self.assertEqual(paths(mercy, W(50, consent=False)), {"drag"})
        self.assertTrue(paths(T(word=True, surge=True), W(35)))
        self.assertFalse(paths(T(word=True, surge=True), W(30)))
        self.assertEqual(paths(cleric, W(65)), {"ordinary"})
        self.assertFalse(paths(none, W(65)))

    def test_positions(self):
        self.assertEqual(len(fx.geometry()), 20)
        for m in fx.grid_policy.MODES:
            for dist in (50, 55, 60):
                x = dist // 5
                # Start at the flank. For every shove the ally moves to a
                # free square, followed by the actor. One diagonal only.
                start = (x, -1)
                locations = [start, (x - 1, 0)]
                for i in range(x, 13):
                    self.assertEqual(fx.lifeline_grid.feet(m, locations[-1], (i, 0)), 5)
                    locations.append((i, 0))
                self.assertEqual(
                    sum(fx.lifeline_grid.feet(m, a, b) for a, b in pairwise(locations)),
                    70 - dist,
                )
                for n in (1, 2, 3):
                    hero = T(potion=True, attacks=n)
                    self.assertEqual(
                        bool(paths(hero, W(dist, hand=False, shove=True))),
                        n >= (65 - dist) // 5,
                    )
        self.assertFalse(paths(T(potion=True), W(60, hand=False)))
        self.assertFalse(paths(T(potion=True), W(60, hand=False, shove=True, used=25)))
        self.assertTrue(paths(T(word=True), W(60, hand=False, shove=True, used=25)))

    def test_rotating(self):
        self.assertEqual(len(survey.ORDERS), 18)
        for i in (0, 1):
            self.assertEqual(sum(t[i] == 0 for t in survey.ORDERS), 6)
        self.assertEqual(Counter(t[2] for t in survey.ORDERS), {1: 6, 2: 6, 3: 6})
        survey.run()
        q = data(survey.PUBLIC / "positions.csv.gz")
        rows = {v["identity"]: v for v in q if v["role"] != "build"}
        self.assertEqual(rows["Ref"]["second"], "1/78")
        self.assertEqual(rows["Wizard"]["second"], "1/6")
        self.assertEqual(rows["Monk/Warrior of Mercy/XPHB"]["second"], "29/78")
        self.assertEqual(sum(v["far"] != "0" for v in q), 5)
        self.assertTrue(all(v["nearVial"] == "1" and v["cold"] == "0" for v in q))
        self.assertEqual(
            [v["identity"].split("：")[-1] for v in q if v["nearPush"] != v["noHand"]],
            ["远程武器专家"],
        )


class Supply(unittest.TestCase):
    def setUp(self):
        self.stock = store.Stock(18000, (4, 0, 0, 0), 0)
        self.earned = store.Progress(False, True, True, True, True, True)
        self.shop = store.Visit(10, 65, True, True)

    def test_different_renown(self):
        store.verify()
        self.assertEqual(self.earned.score, 10)
        self.assertEqual(replace(self.earned, returned=False).score, 9)
        self.assertEqual(store.Progress().score, 3)
        self.assertEqual(
            [store.price("heal", n) for n in (3, 9, 10, 25, 50)],
            [5000, 5000, 4500, 4250, 3750],
        )
        self.assertEqual(store.price("superior", 10), 200000)
        self.assertEqual(store.price("superior", 25), 170000)
        self.assertEqual(len(list(store.prices())), 84)

    def test_vial(self):
        wishes = ("heal",) * 4
        self.assertEqual(
            len(
                self.stock.purchase(
                    0, wishes, replace(self.earned, returned=False), self.shop
                ).paid
            ),
            3,
        )
        bag = self.stock.purchase(0, wishes, self.earned, self.shop)
        self.assertEqual((bag.coins, bag.clock, len(bag.paid)), (0, 75, 4))
        with self.assertRaises(ValueError):
            bag.handoff(2, 0, 1, at=73, verified=True)
        bag = bag.handoff(2, 0, 1, at=74 + 2, verified=True)
        self.assertRaises(
            ValueError, bag.healing, 2, 0, at=80, gap=65, touch=True, bonus=True
        )
        for kw in (
            {"gap": 65, "touch": False, "bonus": True},
            {"gap": 65, "touch": True, "bonus": False},
        ):
            self.assertRaises(ValueError, bag.healing, 2, 1, at=80, **kw)
        bag, ok = bag.healing(2, 1, at=80, gap=60, touch=True, bonus=True)
        self.assertFalse(ok)
        self.assertRaises(
            ValueError, bag.healing, 2, 1, at=81, gap=65, touch=True, bonus=True
        )
        sub, ok = bag.healing(0, 0, at=82, gap=65, touch=True, bonus=True)
        self.assertTrue(ok)
        self.assertEqual(sum(t[1] is None for t in sub.paid), 2)
        self.assertRaises(
            ValueError,
            self.stock.purchase,
            0,
            wishes,
            self.earned,
            replace(self.shop, returned=False),
        )

    def test_journey(self):
        q = {
            "entrance_active": True,
            "at_rampart": True,
            "rampart_active": True,
            "back_at_house": True,
            "back_on_site": True,
            "travel": 12,
            "trade": 33,
        }
        self.assertEqual(store.shuttle_time(**q), 57)
        q["rampart_active"] = False
        self.assertEqual(store.shuttle_time(**q), 63)
        q["entrance_active"] = False
        self.assertIsNone(store.shuttle_time(**q))

    def test_mana(self):
        p = link.Stock(True, (), 3, 3)
        bag = store.Stock(250000, (0, 1, 1, 1), 0).purchase(
            1, ("mana", "greater", "superior"), self.earned, self.shop
        )
        req = {
            "before": replace(p, pact=2),
            "full": p,
            "bonus": True,
            "rank": 5,
            "pact": True,
            "at": 83,
        }
        for index in (0, 1):
            self.assertRaises(ValueError, bag.mana, index, 1, **req)
        spent, live = bag.mana(2, 1, **req)
        self.assertEqual(p, live)
        self.assertRaises(ValueError, spent.mana, 2, 1, **req)
        self.assertRaises(ValueError, bag.mana, 2, 1, **(req | {"before": p}))
        self.assertRaises(
            ValueError, bag.mana, 2, 1, **(req | {"rank": 8, "pact": False})
        )
