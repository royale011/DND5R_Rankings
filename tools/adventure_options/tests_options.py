"""Fast offline checks; includes adversarial inputs, no local source cache required."""

import json
import lzma
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

import halls
import policy_costs as pc
import receipts

DIR = Path(sys.argv.pop()) if len(sys.argv) > 1 else receipts.SAVED


class Pilot(unittest.TestCase):
    def setUp(self):
        self.keys = frozenset({"order", "attack", "reserve"})
        self.cover = pc.Coverage(
            True, self.keys, self.keys, frozenset({"order", "reserve"})
        )
        self.offers = [j % 17 for j in range(572)]

    def test_source_and_choice_drift_blocks_even_a_free_lookup(self):
        for bad in (
            pc.Coverage(),
            pc.Coverage(False, self.keys, self.keys, self.keys),
            pc.Coverage(True, self.keys, self.keys, self.keys | {"new-attack"}),
            pc.Coverage(True, self.keys, self.keys - {"reserve"}, self.keys),
        ):
            self.assertFalse(pc.pilot(bad, self.offers))
            self.assertFalse(pc.choose(bad, [(99, 1)] * 4, 16).use_table)
        self.assertFalse(pc.pilot(self.cover, [0] * 572))
        with self.assertRaises(ValueError):
            pc.pilot(self.cover, [17] * 572)
        with self.assertRaises(ValueError):
            pc.pilot(self.cover, self.offers[1:])

    def test_keep_each_opening_once(self):
        a = pc.pilot(self.cover, self.offers)
        self.assertEqual(len(a), 4)
        b = pc.pilot(self.cover, self.offers, swap=True)
        early = []
        for (first, second), (third, fourth) in zip(a, b, strict=True):
            self.assertEqual((first, second), (fourth, third))
            for q in (first, second):
                self.assertEqual(len(q), 16)
                self.assertEqual(sum(j < 286 for j in q), 8)
                early.extend(q)
        self.assertEqual(len(set(early)), 128)
        self.assertEqual(len(set(range(572)) - set(early)), 444)

    def test_reserve_fresh_groups(self):
        total = set()
        for x in (0, 64, 128):
            batches = pc.pilot(self.cover, self.offers, start=x)
            ids = {j for row in batches for methods in row for j in methods}
            self.assertFalse(total & ids)
            total.update(ids)
        self.assertEqual(len(total), 384)
        with self.assertRaises(ValueError):
            pc.pilot(self.cover, self.offers, start=223)
        mixed = [(5.0, 2.0)] * 3 + [(1.0, 4.0)]
        self.assertFalse(pc.choose(self.cover, mixed, 128).use_table)
        self.assertTrue(pc.choose(self.cover, mixed, 128, unanimous=False).use_table)

    def test_costs_can_only_remove_a_shortcut(self):
        yes = [(5.0, 2.0)] * 4
        self.assertTrue(pc.choose(self.cover, yes, 64).use_table)
        self.assertFalse(pc.choose(self.cover, yes, 0).use_table)
        self.assertFalse(pc.choose(self.cover, yes, 64, extra_seconds=2000).use_table)
        self.assertFalse(pc.choose(self.cover, yes[:3], 64).use_table)
        self.assertFalse(pc.choose(self.cover, yes[:2] + [(2, 5)] * 2, 64).use_table)
        with self.assertRaises(ValueError):
            pc.choose(self.cover, [(float("inf"), 2)] * 4, 14)


class Panels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        receipts.check(DIR)
        cls.data = json.loads(lzma.decompress((DIR / "cases.json.xz").read_bytes()))

    def test_against_missing_and_repriced_outcomes(self):
        prices = self.data["bridge"]
        k = "team-support"
        with self.assertRaises(ValueError):
            receipts.check_panels(prices | {k: prices[k][:-1]})
        altered = [list(row) for row in prices[k]]
        i = next(i for i, r in enumerate(altered) if r[5] and not r[6])
        altered[i][6] = 1
        with self.assertRaises(ValueError):
            receipts.check_panels(prices | {k: altered})

    def test_no_free_help_or_unused_die_gain(self):
        lookup = {
            (r["style"], r["mode"]): r
            for r in receipts.check_panels(self.data["bridge"])
        }
        self.assertEqual(lookup["alone", "team"]["passed"], 414)
        self.assertEqual(lookup["support", "team"]["passed"], 8870)
        self.assertEqual(lookup["support", "fixed"]["mean"], 710)
        self.assertEqual(lookup["support", "team"]["charged"], 3326)
        self.assertEqual(
            lookup["support", "parent"]["mean"], lookup["support", "fixed"]["mean"]
        )

    def test_missing_or_unpaid_movement(self):
        with self.assertRaises(ValueError):
            receipts.check_roads(self.data["road"][:-1])
        with self.assertRaises(ValueError):
            receipts.check_light(
                {
                    "journal": {
                        "mode": "team",
                        "initial": 12,
                        "remaining": 12,
                        "paid": [],
                    },
                    "checks": [
                        {"action": "approach patient", "charged": 31, "budget": 30}
                    ],
                }
            )

    def test_score_agreement_is_weaker_than_equivalence(self):
        a = {
            (r["style"], r["mode"]): r for r in receipts.check_roads(self.data["road"])
        }
        b, c = a["original", "fixed"], a["reach", "fixed"]
        self.assertEqual(
            (b["unchanged"], c["unchanged"], c["invalidated"]), (21, 19, 2)
        )
        self.assertEqual(c["different"], 0)
        self.assertEqual(b["deaths"] - c["deaths"], 1)
        self.assertEqual((b["paid"], c["paid"]), (44, 60))

    def test_fork_does_not_share_heroes(self):
        g = object.__new__(halls.engine.FinalRoom)
        card = (1, (2, "S"), frozenset({(0, 1)}))
        g.party = [SimpleNamespace(card=card, slots=[1], hp=20)]
        g.floor = frozenset({(0, 1)})
        with halls.fork():
            one = halls.engine.deepcopy(g)
            one.party[0].slots[0] = 0
            one.party[0].hp = 0
            two = halls.engine.deepcopy(g)
            self.assertEqual((two.party[0].slots, two.party[0].hp), ([1], 20))
            self.assertIs(one.floor, two.floor)
            self.assertIs(one.party[0].card, card)
        self.assertFalse(halls.rigid((1, [])))
        with self.assertRaises(ValueError), halls.fork():
            for _ in range(3):
                halls.engine.deepcopy(g)

    def test_turn_does_not_read_a_future_injury(self):
        hero = SimpleNamespace(
            i=1, hp=7, stock={"wind": 1}, life=SimpleNamespace(maximum=24)
        )
        g = SimpleNamespace(tag="neko", seat=1)
        self.assertTrue(halls.keep_last(g, hero))
        hero.hp = 6
        self.assertFalse(halls.keep_last(g, hero))
        hero.hp = 7
        hero.stock["wind"] = 2
        self.assertFalse(halls.keep_last(g, hero))
        hero.stock["wind"] = 1
        g.seat = 2
        self.assertFalse(halls.keep_last(g, hero))


if __name__ == "__main__":
    unittest.main()
