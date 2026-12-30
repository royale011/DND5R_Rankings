import unittest
from fractions import Fraction as F
from types import SimpleNamespace as View

from strength import road_overview
from strength.adventure import (
    engine_retry,
    engine_review,
    exit_confirm,
    exit_masks,
    gunner_egress,
)
from strength.adventure.captive_report import data
from strength.adventure.ironrot_grid import gap


class ExitSnapshots(unittest.TestCase):
    def test_out_without_the_key(self):
        result = {"crossed": 0, "delivered": 0, "dead": 1, "heroDead": 0, "heroOut": 1}
        view = exit_masks.verify([3, 1, 2, 8, 0, 0], 0, result)
        self.assertEqual(
            (view["selfSafe"], view["friends"], view["open"], view["dead"]),
            (1, 1, 1, 1),
        )
        self.assertEqual((view["selfCrossed"], view["friendsCrossed"]), (0, 0))
        with self.assertRaises(ValueError):
            exit_masks.verify(
                [3, 1, 2, 8, 4, 0], 0, result | {"crossed": 1, "delivered": 1}
            )
        with self.assertRaises(ValueError):
            exit_masks.verify([3, 1, 2, 8, 0, 1], 0, result)

    def test_only_the_awake_cross_after_shift(self):
        parties = [
            View(
                i=i,
                life=View(dead=i == 3, stable=i == 2),
                awake=i < 2,
                hp=10 if i < 2 else 0,
            )
            for i in range(4)
        ]
        game = View(party=parties, out={0, 1, 2}, absent={3})
        row = {
            "crossed": 2,
            "delivered": 1,
            "dead": 1,
            "arrived": 1,
            "heroOut": 1,
            "heroDead": 0,
        }
        record = exit_masks.census(game, row)
        z = exit_masks.verify(record, 2, row)
        self.assertEqual(
            (z["selfSafe"], z["selfCrossed"], z["friends"], z["friendsCrossed"]),
            (1, 0, 2, 2),
        )

    def test_all_observations_and_legacy(self):
        self.assertEqual(exit_confirm.verify(), 98384)
        self.assertEqual(gunner_egress.verify(), 168)
        names = data(exit_confirm.PUBLIC / "exits.csv")
        self.assertEqual(sum(int(r["mixedWouldBeNegative"]) for r in names), 7431)
        self.assertEqual(sum(int(r["savedWithoutCrossing"]) for r in names), 22306)
        self.assertEqual(road_overview.PAGE.read_bytes(), road_overview.render())
        hero = road_overview.payload()["windowsBySeat"][
            "Fighter/Neko Duelist/ObojimaTalesYatamon"
        ]["cases"]["square"]["lives"]["same"]
        self.assertEqual(
            tuple(
                hero[k]
                for k in ("selfSafe", "friends", "selfCrossed", "friendsCrossed")
            ),
            (410, 895, 349, 799),
        )


class AdditionalAttempt(unittest.TestCase):
    def test_help_requires_an_unoccupied_round_trip(self):
        points = [[0, 5, 85], [5, 5, 85], [-5, 10, 85], [10, 10, 85]]
        party = [
            View(pos=x, i=i, active=True, awake=True, speed=30, life=View(prone=False))
            for i, x in enumerate(points)
        ]
        for mode, cost in (("square", 20), ("alternating", 25)):
            g = View(
                party=party,
                shaft=[{"start": v} for v in points],
                absent={0, 1},
                mode=mode,
                sight=lambda a, b, n, mode=mode: gap(mode, a.pos, b.pos) <= n,
            )
            p, q = party[2:]
            p.speed = 30
            path, feet = engine_retry.aid_path(g, p, q)
            self.assertEqual((path[0], path[-1]), (p.pos, p.pos))
            self.assertEqual(cost, feet)
            p.speed = feet - 1
            self.assertIsNone(engine_retry.aid_path(g, p, q))
            p.speed = 30
            g.absent.clear()
            self.assertIsNone(engine_retry.aid_path(g, p, q))

    def test_weight_and_timing(self):
        totals = engine_review.verify()
        self.assertEqual(totals["cases.csv"], 7)
        states = {t["policy"]: t for t in data(engine_review.PUBLIC / "cases.csv")}
        self.assertEqual(F(states["exact"]["suppressed"]), F(899, 10))
        self.assertEqual(F(states["sample"]["suppressed"]), 148)
        self.assertEqual(
            [F(states[k]["sent"]) for k in engine_review.STEPS],
            [120, 193, 163, F(2757, 10), F(1384, 5), F(1617, 5), F(1617, 5)],
        )
        self.assertEqual(states["throughFive"]["fifth"], "23")
        self.assertEqual(states["throughFive"]["fourth"], "0")
        for t in states.values():
            self.assertEqual(
                int(t["paid"]), sum(int(t[k]) for k in ("third", "fourth", "fifth"))
            )
            self.assertEqual(int(t["n"]), 943)
            self.assertEqual(
                4 * F(t["pickup"]), F(t["safe"]) + F(t["unknown"]) + F(t["dead"])
            )
        self.assertEqual(
            sum(int(x["used"]) for x in data(engine_review.PUBLIC / "rolls.csv")), 158
        )
        rescue = data(engine_review.PUBLIC / "triage.csv")
        self.assertEqual(
            [
                sum(int(t["death"]) for t in rescue if t["policy"] == key)
                for key in engine_review.PLANS
            ],
            [115, 50, 32],
        )

    def test_relative_and_absolute_results_can_move_apart(self):
        conditions = data(engine_review.PUBLIC / "change.csv")
        who = next(
            d
            for d in conditions
            if d["name"] == "fighter"
            and d["policy"] == "persist"
            and d["grid"] == "square"
            and d["exit"] == "same"
            and d["input"] == "original"
        )
        self.assertEqual(
            (F(who["archer"]), F(who["front"]), F(who["replacement"])),
            (F(31, 20), F(103, 20), F(243, 20)),
        )
        self.assertLess(F(who["change"]), 0)
        self.assertEqual(F(who["before"]) + F(who["change"]), F(who["after"]))
