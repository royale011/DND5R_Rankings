import unittest
from fractions import Fraction as F
from itertools import permutations

from strength.adventure import mine_groups as study
from strength.adventure import mine_rotation as m
from strength.adventure.captive_report import data


class TimedWindow(unittest.TestCase):
    def test_no_off_turn_signal_or_free_turn(self):
        orders = list(permutations(m.TOGETHER.order))
        self.assertEqual(
            sorted(
                m.Window(t, signal=True).result(1, F(1, 4), 1, F(1, 2)) for t in orders
            ),
            [0, 0, 0, F(1, 4), F(1, 4), 1],
        )
        self.assertEqual(
            m.TOGETHER._replace(signal=False).result(1, F(1, 4), 1, 1), F(1, 4)
        )
        with self.assertRaises(ValueError):
            m.Window(("lookout", "support", "support")).result(1, 1, 1, 1)

    def test_eyewitness_and_access(self):
        vals = (F(7, 10), F(), F(3, 10), F(1, 2))
        self.assertEqual(m.REACH.result(*vals), F(1, 2))
        self.assertEqual(m.RETURNED.result(*vals), F(7, 20))
        for case in (
            m.RETURNED._replace(access=False),
            m.RETURNED._replace(sees_recovery=False),
        ):
            self.assertFalse(case.result(*vals))
        self.assertEqual(m.REACH.result(1, 1, 1, 1), 1)
        with self.assertRaises(ValueError):
            m.REACH.result(*[F(1, 4), 1, 1, 1])

    def test_no_retroactive_sleight_choice(self):
        people = m.decode((study.PUBLIC / study.PANEL).read_bytes())
        h = people["Cleric", "base", ""][0][0]
        other = h._replace(sleight=m.Check(14))
        ref = people[m.BASE][0][0]
        pool = (other, h, ref, ref)
        c = m.previous.route.PANEL
        values = m.evidence(pool, c, 35)
        self.assertEqual({r[0] for r in m.roles(pool, c)}, {0, 1})
        self.assertEqual(values[6], values[0] * (1 + m.probability(h.sleight, 14)) / 2)
        for t in permutations(pool):
            self.assertEqual(m.evidence(t, c, 35), values)

    def test_other_scene_is_not_inferred(self):
        people = m.decode((study.PUBLIC / study.PANEL).read_bytes())
        h = people[m.BASE][0][0]
        with self.assertRaises(ValueError):
            m.evidence([h] * 4, m.previous.floor.Floor(), 10)
        with self.assertRaises(ValueError):
            m.decode(b"[]")


class Population(unittest.TestCase):
    def test_earlier_teams_and_all_rotations(self):
        checks = study.verify()
        self.assertEqual(
            (checks["matched"], checks["trios"], checks["groups"]), (13584, 286, 566)
        )
        self.assertEqual(checks["geometry"], {"primary": "square", "quarantined": {}})
        totals = data(study.PUBLIC / "summary.csv")
        self.assertEqual(len(totals), 12)
        case = next(
            v for v in totals if v["mode"] == "square" and v["case"] == "rubble"
        )
        self.assertEqual(
            [
                int(case[k])
                for k in (
                    "takeNegative",
                    "passNegative",
                    "followNegative",
                    "verifiedNegative",
                )
            ],
            [339, 0, 95, 267],
        )
        rows = data(study.PUBLIC / "routes.csv.gz")
        self.assertEqual(len(rows), 20376)
        for r in rows:
            self.assertEqual(r["rankEligible"], "False")
            self.assertGreaterEqual(F(r["withHelp"]), 0)
            self.assertLessEqual(F(r["withHelp"]), F(r["delay"]))
        self.assertEqual(
            {
                r["verifiedNet"]
                for r in rows
                if r["identity"] == "Wizard" and r["team"] == "trios"
            },
            {"-267/28600"},
        )
