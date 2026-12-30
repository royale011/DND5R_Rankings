from dataclasses import replace
from fractions import Fraction as F
from unittest import TestCase

from strength.adventure import pangil_clash as live
from strength.adventure import pangil_window as roots
from strength.adventure.captive_report import data


class Roots(TestCase):
    def test_hunters(self):
        play = roots.Stand(4, True)
        self.assertEqual([play.incoming(i) for i in range(3, 6)], [0, 0, 50])
        self.assertEqual(play.incoming(5, frozenset({1, 4})), 30)
        self.assertEqual(replace(play, hold="hold").incoming(7), 0)
        self.assertEqual(replace(play, stopped=6).incoming(6), 0)
        self.assertRaises(ValueError, play.incoming, 6, frozenset({6}))
        self.assertRaises(ValueError, replace, play, stopped=1)

    def test_person_and_term(self):
        e = roots.Resolution(30, None, 42, 23, 60, "party")
        self.assertIsNone(e.facts(31)["saved"])
        self.assertEqual(e.facts(43), {"saved": False, "report": None, "cleared": True})
        self.assertEqual(e.facts(60), {"saved": False, "report": True, "cleared": True})
        self.assertTrue(replace(e, secured=36).facts(62)["saved"])
        self.assertRaises(ValueError, replace, e, witness="dragon")
        self.assertRaises(ValueError, replace, e, secured=44)
        self.assertRaises(ValueError, replace, e, received=22)
        self.assertRaises(ValueError, replace, e, found=None)
        self.assertEqual(
            replace(e, died=None, secured=31, witness="dragon").facts(60),
            {"saved": True, "report": True, "cleared": True},
        )

    def test_map(self):
        self.assertEqual(roots.move("square"), roots.START)
        self.assertEqual(roots.move("alternating")[-1], (9, 15))
        for m in roots.grid.MODES:
            for i in range(4):
                roots.audit(m, i, roots.move(m))
        self.assertRaises(
            roots.grid.RangeConflict, roots.audit, "alternating", 3, roots.START
        )
        self.assertEqual(
            roots.ends.blisters([(1, 15, "radiant"), (2, 11, "fire"), (0, 20, "acid")]),
            (30, 0, 8, 30),
        )

    def test_source(self):
        roots.build()
        for z in data(roots.PUBLIC / "hunters.csv"):
            self.assertEqual(
                int(z["clear"]) + int(z["down"]) + int(z["outside"]), int(z["n"])
            )
            self.assertGreaterEqual(int(z["link"]), int(z["truce"]))
        for z in data(roots.PUBLIC / "path.csv.gz"):
            self.assertLessEqual(F(z["standDown"]), F(z["proof"]))
            self.assertEqual(F(z["ifHonored"]), F(z["hold"]) + F(z["secondAfterMiss"]))


def team(escape="solo", intervene="watch"):
    return live.Fight(
        "square",
        live.base.SEEDS[0],
        "none",
        potent=False,
        stance=roots.Stand(1),
        stun=False,
        breath=True,
        study=True,
        escape=escape,
        intervene=intervene,
    )


class Bakunawa(TestCase):
    def test_group_damage(self):
        h = team()
        h.round = 1
        for _ in range(3):
            h.hunters()
        self.assertTrue(h.boss.dying)
        self.assertFalse(h.boss.dead)
        self.assertFalse(h.rescue("leave"))
        h.hunters()
        self.assertTrue(h.boss.dead)
        h = team(intervene="revive")
        h.round = 1
        h.boss.harm(150)
        self.assertTrue(h.rescue("revive"))
        self.assertEqual(h.slots["Druid"], [3, 3, 3, 3, 2])
        self.assertEqual(h.counter["raiseDragon"], 1)
        self.assertGreater(h.boss.hp, 0)

    def test_cover_and_reactions(self):
        for escape, expected in (("solo", {0}), ("pair", set()), ("blocked", {0, 2})):
            h = team(escape)
            h.round = 2
            h.swallowed.update({0, 2})
            h.action(2)
            self.assertEqual(h.swallowed, expected)
            self.assertEqual(h.slots["Wizard"][3], 3 - int(escape != "blocked"))
        h = team("pair")
        h.round = 1
        h.swallowed.update({0, 2})
        h.team[0].harm(h.team[0].hp)
        h.action(2)
        self.assertEqual(h.swallowed, {0})
        h.action(3)
        self.assertTrue(h.team[0].dying)
        self.assertEqual(h.counter["care"], 0)
        h = team()
        h.swallowed.add(2)
        h.place[0] = (10, 16)
        h.action(2)
        self.assertEqual(h.counter["doorFailed"], 1)
        self.assertIn(2, h.swallowed)
        self.assertEqual(h.slots["Wizard"][3], 2)

    def test_conditional(self):
        live.build()
        table = data(live.PUBLIC / "contact.csv")
        for t in table:
            self.assertEqual(t["rankEligible"], "False")
            self.assertEqual(
                sum(int(t[k]) for k in ("cleared", "dragonDown", "separated", "late")),
                int(t["n"]),
            )
            self.assertLessEqual(int(t["pendingInside"]), int(t["cleared"]))
            if t["replaced"] == "Wizard":
                self.assertEqual(t["door"], "0")
            if t["replaced"] == "Druid":
                self.assertEqual(t["care"], "0")
            if t["plan"] == "silent":
                self.assertEqual(t["door"], "0")
            if t["plan"] == "stand":
                self.assertEqual(t["volley"], "0")
        for m in roots.grid.MODES:
            for p in live.SCENES.values():
                for i in (0, 1, 512, 513):
                    z = live.simulate(m, roots.SEEDS[i], "none", p)
                    self.assertEqual(z["n"], 1)
                    self.assertLessEqual(z["truce"], z["asked"])
