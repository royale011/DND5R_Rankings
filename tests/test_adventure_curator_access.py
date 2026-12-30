import unittest

from strength.adventure import curator_access as entry
from strength.adventure import curator_delivery
from strength.adventure.captive_report import data


class CheckDoors(unittest.TestCase):
    def visit(self, name, rounds=2, post="pedestal", **kw):
        return [
            entry.gate(seed, n, entry.CASES[name], rounds=rounds, post=post, **kw)
            for seed in range(90, 112)
            for n in range(entry.tour.REPS)
        ]

    def test_locked_door_is_not_the_ward(self):
        sensor = self.visit("key")
        self.assertTrue(any(z["ring"] for z in sensor))
        self.assertFalse(any(z["opened"] for z in sensor))
        for condition in ("card", "map", "guide", "none"):
            self.assertFalse(
                any(z["opened"] or z["ring"] for z in self.visit(condition))
            )
        opened = self.visit("both")
        self.assertTrue(any(z["action"] for z in opened))
        self.assertFalse(any(z["ring"] for z in opened))

    def test_three_items_do_not_buy_a_free_square(self):
        for pickup, blocked in zip(
            self.visit("studied"), self.visit("studied", post="entrance"), strict=True
        ):
            self.assertFalse(blocked["stand"] or blocked["action"])
            if pickup["action"]:
                self.assertTrue(blocked["opened"])
                self.assertEqual(blocked["stop"], "guard")
                self.assertEqual(pickup["paid"], 60)

    def test_study_and_time_spent(self):
        short = self.visit("studied", space=59)
        self.assertEqual(short, self.visit("brief"))
        full = self.visit("studied")
        self.assertGreater(
            sum(x["action"] for x in full), sum(x["action"] for x in short)
        )
        for x, y in zip(short, full, strict=True):
            self.assertEqual(x["hide"][0][0], y["hide"][0][0])
            self.assertLessEqual(len(y["hide"]), len(x["hide"]))
            self.assertFalse(x["action"] and not y["action"])
        self.assertFalse(any(x["action"] for x in self.visit("studied", rounds=1)))

    def test_second_lock_attempt_costs_the_action(self):
        relevant = 0
        for one, two in zip(
            self.visit("extra"), self.visit("extra", rounds=3), strict=True
        ):
            if len(one["tools"]) == 2 and one["stand"]:
                relevant += 1
                self.assertTrue(two["action"])
                self.assertFalse(one["action"])
                self.assertEqual(two["at"] - one["at"], 6)
        self.assertGreater(relevant, 0)

    def test_readback(self):
        self.assertEqual(entry.verify(), 700)

    def test_handoff(self):
        self.assertEqual(curator_delivery.verify(), 60)
        paths = data(curator_delivery.PUBLIC / "results.csv")
        self.assertEqual(sum(int(r["atCase"]) for r in paths), 696)
        figures = {
            (r["grid"], r["arm"], r["profile"]): tuple(
                int(r[q]) for q in ("atCase", "delivered", "free", "separate")
            )
            for r in paths
        }
        for mode in entry.GRID.MODES:
            for group in ("both", "studied"):
                self.assertEqual(
                    figures[mode, "base", group], figures[mode, "skip", group]
                )
        self.assertEqual(figures["square", "base", "both"], (54, 41, 24, 17))
        self.assertEqual(figures["square", "base", "studied"], (62, 46, 28, 18))
        self.assertEqual(figures["square", "ward", "studied"], (62, 47, 29, 18))
