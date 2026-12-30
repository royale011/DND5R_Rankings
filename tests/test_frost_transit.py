import unittest
from fractions import Fraction as F
from itertools import combinations, product

from strength.adventure import frost_transit as go
from strength.adventure.frost_response import death
from strength.adventure.mission_registry import Span


class Dock(unittest.TestCase):
    def test_movement(self):
        self.assertEqual(
            [go.Passage("drag").walking(d) for d in (15, 30, 45, 60, 90)],
            [1, 2, 2, 3, 4],
        )
        for how in ("bonus", "action"):
            self.assertEqual(
                [go.Passage(how).walking(d) for d in (30, 35, 60, 90)], [1, 2, 2, 2]
            )
        self.assertRaises(ValueError, go.Passage("wind").walking, 40)
        self.assertEqual(go.Passage("wind", 55).walking(60), 2)
        self.assertRaises(ValueError, go.Passage("bonus").walking, 57)

    def test_ship_or_mooring(self):
        for what, done, score in (
            ("healed", True, Span.point(1)),
            ("carried", True, Span.point(1)),
            ("died", False, Span(F(1, 2), 1)),
            ("interrupted", False, Span(0, 1)),
            ("carried", False, Span(F(1, 2), 1)),
        ):
            r = go.witness(turn=2, needed=1, journey=180, condition=what, arrived=done)
            self.assertEqual(r.score, score)
            if done:
                self.assertEqual((r.dock, r.ascent), (18, 198))
        self.assertRaises(
            ValueError,
            go.witness,
            turn=2,
            needed=0,
            journey=60,
            condition="died",
            arrived=True,
        )

    def test_death(self):
        names = ("awake", "stable", "down", "dead")
        for n in (1, 2, 3):
            counts = [0] * 4
            for dice in product(range(1, 21), repeat=n):
                s = f = 0
                for die in dice:
                    status, s, f = death(die, 90, successes=s, failures=f)
                    if status != "down":
                        break
                counts[names.index(status)] += 1
            self.assertEqual(tuple(F(v, 20**n) for v in counts), go.falling(n))
        self.assertEqual(go.falling(5)[2], 0)
        for n in range(6):
            self.assertEqual(go.survival(n, medicine=None), 1 - go.falling(5)[3])
            self.assertEqual(go.survival(n, medicine=10), 1 - go.falling(n)[3])
            self.assertLessEqual(go.survival(n + 1), go.survival(n))

    def test_protected_counts(self):
        rows = list(go.windows())
        self.assertEqual(len(rows), 128)
        for x in rows:
            self.assertEqual(
                x["confirmedThroughThisPath"],
                (x["quietWithCare"] + x["securedDock"]) / 2,
            )
            self.assertLessEqual(x["quietWithoutCare"], x["quietWithCare"])
            self.assertLessEqual(x["quietWithCare"], x["aliveToBoard"])
            self.assertEqual(x["securedDock"], F(3, 4) ** x["study"])
            if x["method"] != "drag":
                self.assertEqual(x["confirmedThroughThisPath"], x["securedDock"])

    def test_issue(self):
        all_members = tuple(range(4))
        s = go.purchase(all_members, (2,))
        self.assertEqual((s.coins, go.on_hand(s)), (0, {0, 1, 3}))
        for cash, earn, available, n in (
            (180, False, 4, 3),
            (180, True, 4, 4),
            (200, True, 1, 1),
            (0, True, 4, 0),
        ):
            self.assertEqual(
                len(
                    go.on_hand(
                        go.purchase(
                            all_members, cash=cash, available=available, delivered=earn
                        )
                    )
                ),
                n,
            )
        self.assertRaises(ValueError, go.purchase, (0, 0))
        self.assertRaises(ValueError, go.purchase, (0,), (2,))
        self.assertRaises(ValueError, go.purchase, (4,))
        self.assertEqual(len(list(go.restored())), 24)

    def test_prior_allocation_independent_of_turn(self):
        # Reference test over every order of the three partners and who has the vial.
        for group in product((False, True), repeat=4):
            for n in range(5):
                for held in combinations(range(4), n):
                    rate = F(
                        sum(a in held or group[a] for a, b, c in go.survey.ORDERS), 18
                    )
                    self.assertEqual(go.availability(group, frozenset(held)), rate)
        group = False, True, False, True
        self.assertNotEqual(
            go.availability(group, frozenset([1])),
            go.availability(group, frozenset([2])),
        )
        self.assertRaises(ValueError, go.availability, {"near": "7/9"}, frozenset([2]))

    def test_no_lookahead(self):
        for team in product(
            (
                (True, True, True),
                (True, False, True),
                (True, False, False),
                (False, False, False),
            ),
            repeat=4,
        ):
            x = go.supply_test(team)
            for n in (1, 2, 3):
                allowed = list(combinations(range(4), n))
                for i, rule in ((0, "priority"), (2, "quick")):
                    missing = sum(not member[i] for member in team)
                    opts = [
                        held
                        for held in allowed
                        if sum(not team[j][i] for j in held) == min(n, missing)
                    ]
                    rate = F(
                        sum(
                            a in held or team[a][1]
                            for held in opts
                            for a, b, c in go.survey.ORDERS
                        ),
                        len(opts) * 18,
                    )
                    self.assertEqual(rate, x[rule + str(n)])

    def test_checks(self):
        go.run()
        rows = go.data(go.PUBLIC / "holders.csv.gz")
        ref = next(row for row in rows if row["identity"] == "Ref")
        self.assertEqual(F(ref["without"]), F(8, 39))
        self.assertEqual(F(ref["any1"]), F(21, 52))
        self.assertEqual(sum(F(t["without"]) > F(ref["without"]) for t in rows), 201)
        self.assertTrue(
            all(t["enough"] == "1" and t["empty"] == t["without"] for t in rows)
        )
