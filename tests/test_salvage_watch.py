"""No partial ship relay is a completed recovery or an implicit attack spell."""

import csv
import json
import unittest
from collections import Counter
from fractions import Fraction as F
from itertools import pairwise, product
from pathlib import Path
from tempfile import TemporaryDirectory

from strength.adventure import salvage_watch as ship
from strength.storage import ROOT

DATA = ROOT / "docs/work-notes/salvage-20261218"


class Deck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = json.loads((DATA / "audit.json").read_bytes())
        cls.team = cls.meta["people"]

    def test_exact_threshold_is_a_per_turn_event(self):
        count = sum(sum(roll) >= 20 for roll in product(range(1, 7), repeat=6))
        self.assertEqual(ship.trigger(), F(count, 6**6))
        self.assertEqual(sum(n * p for n, p in ship.rolls(6).items()), 21)
        self.assertFalse(ship.respite(19))
        self.assertFalse(ship.respite(10) or ship.respite(10))
        self.assertTrue(ship.respite(20))
        self.assertLess(ship.trigger(), F(2, 3))
        with self.assertRaises(ValueError):
            ship.respite(True)

    def test_tide_and_movement(self):
        self.assertEqual([ship.boat(n) for n in [1, 2, 3, 4, 5, None]], [11, 12, 13, 14, 14, 14])
        self.assertEqual([ship.stride(s) for s in [7, 8, 11, 12, 16, 17, 18]], [0, 0, 0, 5, 5, 5, 10])
        self.assertEqual(ship.deadline(13, None, 20, 10, True, False), 14)
        self.assertIsNone(ship.deadline(13, None, 20, 10, True, True))
        self.assertIsNone(ship.deadline(13, None, 20, 5, False, False))
        self.assertEqual(ship.deadline(12, None, 20, 5, False, False), 14)
        self.assertIsNone(ship.deadline(14, None, 0, 10, True, False))
        self.assertEqual(ship.deadline(10, 1, 10, 10, True, False), 11)
        with self.assertRaises(ValueError):
            ship.deadline(7, 3, 6, 10, True, False)

    def test_carrier_risk_occurs_even_on_a_success(self):
        solo = ship.relay(self.team, "guard", rolled=False)
        pair = ship.relay(self.team, "guide-first", rolled=False)
        self.assertEqual(solo["unopposed"], F(91, 100))
        self.assertEqual(pair["unopposed"], F(973, 1000))
        # Twelve HP can tolerate at most one fixed seven-damage hit.
        guard = F(13, 20) ** 4 + 4 * F(7, 20) * F(13, 20) ** 3
        guide = F(14, 20) ** 4 + 4 * F(6, 20) * F(14, 20) ** 3
        self.assertEqual(solo["handed"], F(91, 100) * guard)
        self.assertEqual(pair["handed"], F(973, 1000) * guard * guide)
        self.assertLess(pair["handed"], solo["handed"])
        self.assertGreater(
            ship.relay(self.team, "guide-first", hurt=False)["handed"],
            ship.relay(self.team, "guard", hurt=False)["handed"],
        )
        self.assertEqual(ship.relay(self.team, "guide-first", rule="help")["pick"], F(7, 10))
        self.assertEqual(ship.relay(self.team, "guard-first", rule="help")["pick"], F(3, 4))

    def test_do_not_grant_delayed_actors_free_rounds(self):
        for plan in ["guard", "guard-first", "guide-first"]:
            for hp in [True, False]:
                for slots in [0, 1, 2, 3]:
                    p = [
                        ship.relay(self.team, plan, start=i, exposed=10, hurt=hp, resources=slots)
                        for i in range(10, 14)
                    ]
                    for r in p:
                        self.assertEqual(r["withCast"] + r["interruptedWithCast"] + r["wetWithCast"], 1)
                        self.assertLessEqual(r["expectedSlots"], slots)
                    if slots == 0:
                        self.assertTrue(all(x["handed"] >= y["handed"] for x, y in pairwise(p)))
        with self.assertRaises(ValueError):
            ship.relay(self.team, "guard", start=10, exposed=12)
        with self.assertRaises(ValueError):
            ship.relay(self.team, "guard", resources=4)

    def test_next_turn_shield_expires_and_initiative_matters(self):
        terms = [
            ship.relay(self.team, "guide-first", start=11, call=1, timing=k, resources=2)
            for k in ship.TIMINGS
        ]
        self.assertGreater(terms[0]["withCast"], terms[1]["withCast"])
        self.assertGreater(terms[1]["withCast"], terms[2]["withCast"])
        self.assertGreater(terms[0]["expectedSlots"], terms[2]["expectedSlots"])
        self.assertEqual(ship.relay(self.team, "guard", resources=0)["gain"], 0)
        for paid, protected, weight in ship.masks(11, 10, 3, True, True):
            self.assertTrue(set(protected) <= set(paid) and len(paid) <= 3 and weight > 0)

    def test_rebuild_ledger(self):
        self.assertFalse(self.meta["rankEligible"])
        self.assertEqual(Counter(r["paid"] for r in self.meta["cards"]["trials"]), Counter([0, 0, 2, 3]))
        with TemporaryDirectory() as tmp:
            dest = Path(tmp) / "out"
            ship.study(dest)
            for path in DATA.iterdir():
                self.assertEqual(path.read_bytes(), (dest / path.name).read_bytes())
        for name, k in [("relay", "count"), ("clocks", "observations")]:
            with (DATA / (name + ".csv")).open(encoding="utf-8-sig") as f:
                self.assertEqual(len(list(csv.DictReader(f))), self.meta[k])
