import unittest
from collections import Counter
from fractions import Fraction as F
from types import SimpleNamespace

from strength import road_overview
from strength.adventure import (
    blast_review,
    blast_status,
    rod_movement,
    rod_review,
    rod_shares,
)
from strength.adventure import delivery_bounds as intervals
from strength.adventure import repeated_scoring as scoring
from strength.adventure.captive_report import data


class TestRod(unittest.TestCase):
    def test_reaction_payment(self):
        class Member:
            def __init__(self, profession, focus=0):
                self.bonus = True
                self.stock = Counter(focus=focus)
                self.profession = profession

            def level(self, name):
                return 13 if self.profession == name else 0

            def debit(self, k):
                self.stock[k] -= 1

        for name, points, action, dash in (
            ("Rogue", 0, "disengage", False),
            ("Monk", 1, "wind", True),
            ("Monk", 0, "disengage", False),
            ("Fighter", 0, "risk", False),
        ):
            p = Member(name, points)
            self.assertEqual(rod_movement.spend(p, True), (action, dash))
            self.assertEqual(p.stock["focus"], 0)
            self.assertEqual(rod_movement.spend(p, True), ("risk", False))
        prior = [1, 0, "combine", [0, 5, 85], 1]
        move = [1, 0, "risk", 0, 0, 30, 0, 0, 5, 1]
        strike = [
            1,
            0,
            "response",
            2,
            [-5, 15, 85],
            [0, 5, 85],
            [0, 0, 85],
            15,
            27,
            12,
            15,
        ]
        self.assertEqual(
            rod_review.event_checks([prior, move, strike], "square", "press")[
                "response"
            ],
            1,
        )
        with self.assertRaises(ValueError):
            rod_review.event_checks([prior, move, strike, strike], "square", "press")
        with self.assertRaises(ValueError):
            rod_review.event_checks([prior], "square", "clear")
        inside = [*strike[:6], [0, 5, 85], *strike[7:]]
        with self.assertRaises(ValueError):
            rod_review.event_checks([prior, move, inside], "square", "press")

    def test_verified_movement(self):
        self.assertEqual(rod_review.verify(), 1374)
        totals = {r["policy"]: r for r in data(rod_review.PUBLIC / "totals.csv")}
        self.assertEqual(totals["clear"]["selected"], "0")
        self.assertEqual(totals["relay"]["won"], "34")
        self.assertEqual(totals["relay"]["lost"], "4")
        for row in totals.values():
            self.assertEqual(int(row["n"]), 43472)
            self.assertEqual(int(row["acquired"]), 32915)
            self.assertEqual(
                int(row["delivered"]) - int(totals["prior"]["delivered"]),
                int(row["won"]) - int(row["lost"]),
            )

    def test_independent_steps_and_preview(self):
        self.assertEqual(rod_shares.verify(), 3168)
        self.assertEqual(rod_shares.part(F(1), F(1), F(1), 1), (F(1),) * 3)
        self.assertEqual(rod_shares.part(F(1), F(0), F(0), 1), (F(0), F(1, 4), F(0)))
        with self.assertRaises(ValueError):
            rod_shares.part(F(1), F(0), F(1), 1)
        view = road_overview.payload()["stageShare"]
        for x in data(rod_shares.PUBLIC / "seats.csv"):
            if x["method"] != "prior" or x["style"] == "mean":
                continue
            for k in ("removal", "extraction"):
                pane = view[x["input"]][x["grid"]][x["batch"]][x["exit"]][k]
                value = pane["counts"][x["name"]][int(x["style"] == "front")]
                self.assertEqual(F(value, pane["scale"]), F(x[k]))


class TestReturns(unittest.TestCase):
    def test_no_promotion(self):
        design = scoring.Design(())
        rows = intervals.value((1, 1, 0, 0, intervals.OPEN), "lit", "upper")
        self.assertEqual(design.collapse(rows[1]), (F(1, 4), F(1)))
        with self.assertRaises(ValueError):
            design.collapse(rows[1], formal=True)
        case = (1, 1, 0, 0, intervals.VERIFIED)
        self.assertEqual(intervals.value(case, "prior", "prior")[1].low, F(1, 4))
        for leaf in intervals.value(case, "lit", "lit"):
            self.assertEqual((leaf.low, leaf.high), (1, 1))
            with self.assertRaises(ValueError):
                design.collapse(leaf, formal=True)
        with self.assertRaises(ValueError):
            intervals.value((1, 1, 1, 1, intervals.VERIFIED), "lit", "repeat")
        with self.assertRaises(ValueError):
            intervals.value(case, "auto", "unknown")

    def test_draws_are_paired_and_visible(self):
        self.assertEqual(intervals.verify(), 576)
        tables = road_overview.payload()["returnStudy"]
        for t in data(intervals.PUBLIC / "intervals.csv"):
            for v in ("removal", "extraction", "delivery"):
                f = tables[t["input"]][t["grid"]][t["batch"]][t["exit"]][
                    t["condition"]
                ][v]
                n = ("archer", "front").index(t["style"])
                self.assertEqual(
                    F(f["counts"][t["name"]][n], f["scale"]), F(t[v + "TwoTasks"])
                )
                self.assertLessEqual(int(t["upperRoom"]), int(t["open"]))
                self.assertEqual(int(t["open"]) + int(t["confirmed"]), int(t["starts"]))
                self.assertLess(F(t[v + "Low"]), F(t[v + "High"]))


class TestAftermath(unittest.TestCase):
    def test_fall_independent_of_grip(self):
        p = SimpleNamespace(
            i=1,
            hp=0,
            active=True,
            pos=[5, 0, 50],
            flying=False,
            climbing=True,
            floating=False,
            awake=False,
            life=SimpleNamespace(dead=False, failed=0),
        )

        def injury(value):
            self.assertEqual(value, 18)
            p.life.failed += 1

        p.life.harm = injury
        g = SimpleNamespace(
            absent=set(),
            out=set(),
            party=[p],
            line=1,
            loose=True,
            dropped=(5, 0, 50),
            rng=SimpleNamespace(dice=lambda k, n, d: 18 if (n, d) == (5, 6) else -1),
        )
        body, drop = blast_status.gravity(g, [0, 4])
        self.assertEqual(
            (body[0][6], p.pos, g.dropped, drop), (1, [5, 0, 0], (5, 0, 0), [5, 0, 50])
        )
        self.assertEqual(blast_status.gravity(g, [0, 0]), ([], []))
        g.dropped = (5, 0, 85)
        self.assertEqual(blast_status.gravity(g, [0, 0]), ([], []))

    def test_pending_cases(self):
        self.assertGreater(blast_review.verify(), 300)
        s = data(blast_review.PUBLIC / "summary.csv")[0]
        self.assertEqual(
            [
                int(s[k])
                for k in ("missing", "lower", "alone", "upper", "unresolvedUpper")
            ],
            [5443, 256, 34, 5187, 4807],
        )
        self.assertEqual(
            [int(s[k]) for k in ("falling", "deliveredFalls", "loose")], [242, 113, 94]
        )
        self.assertEqual(int(s["walked"]) + int(s["rescues"]), 222)
        self.assertEqual(blast_review.unaided(1, 0), F(167, 400))
        self.assertEqual(blast_review.unaided(0, 0), F(4761, 8000))
        self.assertEqual(int(s["completed"]), 222)

    def test_shared_explosion_not_four_independent_damage_rolls(self):
        q = blast_review.survival()[0]
        self.assertEqual(q["allFourDefeated"], q["atLeast142"] * F(9, 10) ** 4)
        self.assertGreater(q["allFourDefeated"], q["oneDefeated"] ** 4)
        self.assertLess(q["allFourDefeated"], F(1, 8000))
