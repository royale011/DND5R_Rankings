"""Positive and negative controls. Run in an isolated interpreter with no borrowed private builds."""

import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

import cohorts
import decisions as d
import display
import evidence
import hot
import one_choice
import precision
import scene
import tally

from strength.adventure.validation import digest, encode
from strength.storage import checksum


def foe(name="A", feet=5, **kw):
    return d.Target(
        name, feet, False, False, 0, True, False, False, False, False
    )._replace(**kw)


def view(*targets, **kw):
    return d.Menu("dex", "", 20, True, 2, True, False, False, targets)._replace(**kw)


def proposed(menu, mode):
    p = d.policies(menu.build)[mode]
    x = d.decide(menu, p)
    if x != d.lookup(menu, p):
        raise AssertionError("cached a different plan")
    return x


class Choices(unittest.TestCase):
    def test_weapon_and_target_before_dice(self):
        close = view(foe(danger=2))
        self.assertEqual(proposed(close, "passive").weapon, d.SHORT)
        self.assertEqual(proposed(close, "protect").weapon, d.LONG)
        self.assertEqual(proposed(close, "shorts").weapon, d.SHORT)
        m = view(
            foe("a", 25, danger=2, sapped=True), foe("b", 35, danger=2), threat=False
        )
        ob = scene.Monitor("dex", "passive", ["protect"], True)
        i = ob.open("trail")
        first, options = ob.plan(i, m)
        self.assertEqual([first.target, options["protect"].target], ["a", "b"])
        self.assertEqual(ob.lost["protect"][2], "choice")
        ob.commit(i, options, False)
        self.assertNotIn("protect", ob.paths)
        self.assertEqual(ob.rolls, 0)

    def test_studied_or_already_spent(self):
        m = view(foe("a"), foe("b", studied=True))
        self.assertEqual(proposed(m, "shorts").target, "b")
        self.assertEqual(proposed(m, "noFocus").target, "a")
        self.assertEqual(proposed(m, "fixedBonus").weapon, d.SHORT)
        self.assertEqual(proposed(m, "viking").weapon, d.LONG)
        self.assertEqual(proposed(m._replace(spent=True), "viking").weapon, d.SHORT)
        self.assertFalse(
            proposed(m._replace(own=False, react=True, hand=d.LONG), "viking").bonus
        )

    def test_only_held_blade_may_react(self):
        m = view(foe(), react=True, own=False, remaining=1)
        self.assertIsNone(proposed(m, "protect"))
        self.assertEqual(proposed(m._replace(hand=d.SHORT), "protect").equip, "keep")
        self.assertIsNone(
            proposed(
                m._replace(ammo=0, targets=(foe(feet=10),), hand=d.LONG), "protect"
            )
        )

    def test_retrieve_and_switch(self):
        m = view(foe(feet=20), threat=False)
        self.assertEqual(proposed(m._replace(hand=d.SHORT), "shorts").equip, "sheathe")
        self.assertIsNone(proposed(m._replace(bow=False, hand=d.LONG), "shorts"))
        self.assertEqual(proposed(m._replace(bow=False), "shorts").equip, "draw")
        self.assertIsNone(proposed(m._replace(bow=False, missing=(d.BOW,)), "shorts"))
        self.assertIsNone(proposed(m._replace(ammo=0), "shorts"))
        thrown = m._replace(build="str", bow=False, hand=d.LONG, ammo=1)
        self.assertEqual(proposed(thrown, "viking").equip, "throw")
        self.assertIsNone(proposed(thrown._replace(ammo=0), "viking"))
        self.assertIsNone(proposed(thrown._replace(targets=(foe(feet=65),)), "viking"))

    def test_approach_can_be_the_fork(self):
        m = view(foe(feet=20, danger=2), threat=False)
        p = d.policies("dex")
        self.assertIsNone(d.intercept(m, p["blade"], 30))
        self.assertIsNone(d.intercept(m, p["step"], 10))
        self.assertEqual(d.intercept(m, p["step"], 15), "A")
        self.assertIsNone(
            d.intercept(m._replace(missing=(d.LONG, d.SHORT)), p["step"], 30)
        )

    def test_one_choice_persists_across_rooms(self):
        o = one_choice.Once("dex", "passive", "protect")
        m = view(foe(danger=2))
        for stage, weapon in (
            ("trail", d.LONG),
            ("station", d.SHORT),
            ("station", d.SHORT),
            ("den", d.LONG),
            ("mouth", d.SHORT),
        ):
            i = o.open(stage)
            action, options = o.plan(i, m)
            self.assertEqual(action.weapon, weapon)
            o.commit(i, options, False)

    def test_reject_unpaid_or_missing_effects(self):
        for build, first, second, hit, why in (
            ("great", "off", "graze", False, "graze"),
            ("great", "off", "graze", True, None),
            ("str", "protect", "fixedBonus", False, None),
            ("str", "protect", "fixedBonus", True, "hit"),
            ("dex", "ordinary", "passive", False, None),
            ("dex", "ordinary", "passive", True, "hit"),
        ):
            with self.subTest(build=build, hit=hit):
                m = view(
                    foe() if build != "dex" else foe(feet=15),
                    build=build,
                    hand={"dex": "", "str": d.LONG, "great": d.GREAT}[build],
                    bow=build == "dex",
                )
                o = scene.Monitor(build, first, [second], True)
                index = o.open("den")
                _, alts = o.plan(index, m)
                self.assertFalse(o.lost)
                o.commit(index, alts, hit)
                self.assertEqual(o.lost[second][2] if second in o.lost else None, why)
                if not why:
                    self.assertNotEqual(o.paths[first], o.paths[second])

    def test_projection_writes_child_intent(self):
        m = view(foe(danger=2))
        parent = proposed(m, "protect")
        child = proposed(m, "viking")
        self.assertEqual(parent.physical, child.physical)
        self.assertNotEqual(parent, child)
        summary = ["source", digest([[parent]]), [1], None, {"miss": 1}]
        stream = [[[m, None, parent, False]]]
        output, why = hot.project("dex", stream, summary)
        self.assertEqual((output[1], why), (digest([[child]]), "miss"))
        stream[0][0][-1] = True
        self.assertEqual(hot.project("dex", stream, summary), (None, "hit"))
        pre = view(foe(studied=True))
        self.assertEqual(
            hot.project(
                "dex", [[[pre, None, proposed(pre, "protect"), False]]], summary
            ),
            (None, "choice"),
        )
        with self.assertRaises(ValueError):
            hot.project("str", stream, summary)

    def test_road_state_compared_by_value(self):
        a = [None, None, (3, 0, 0, 1, 0), "signed"]
        b = [None, None, [3, 0, 0, 1, 1], "signed"]
        self.assertTrue(hot.same_entry(a, b))
        b[2][0] = 2
        self.assertFalse(hot.same_entry(a, b))
        b[2][0] = 3
        b[3] = "other"
        self.assertFalse(hot.same_entry(a, b))
        b[3] = "signed"
        b[2][3] = True
        self.assertFalse(hot.same_entry(a, b))

    def test_both_blades_available(self):
        ob = precision.Cautious()
        scene = ob.open("trail")
        m = view(foe(danger=2))
        self.assertEqual(ob.plan(scene, m)[0].weapon, d.SHORT)
        self.assertEqual(ob.plan(scene, m._replace(hand=d.LONG))[0].weapon, d.LONG)
        self.assertEqual(
            ob.plan(scene, m._replace(missing=(d.SHORT,)))[0].weapon, d.LONG
        )
        self.assertEqual(
            ob.plan(scene, m._replace(react=True, own=False, hand=d.LONG))[0].weapon,
            d.LONG,
        )

    def test_checked_dimensions(self):
        self.assertEqual(scene.distance("square", (1, 1), 2, (4, 4), 1), 10)
        self.assertEqual(scene.distance("alternating", (1, 1), 2, (4, 4), 1), 15)
        with self.assertRaises(ValueError):
            scene.distance("guess", (1, 1), 1, (5, 4), 2)


class Conditions(unittest.TestCase):
    def test_until_next_turn(self):
        class Parent:
            def advantage(self, key, good=False, bad=False, faces=20):
                return good, bad

            def round_turn(self, uid):
                pass

        class Turn(scene.Combat, Parent):
            def log_control(self, *args):
                pass

        g = Turn()
        g.slot = g.cursor = g.had_turn = g.tick = 0
        g.observer = NS(records=[["den", [], []]], rolls=0)
        p = NS(i=0, study=(("A", 2), ("B", 3)), hp=15)
        a = NS(i="A")
        g.party = [p]
        g.turns = {0: 2}
        g.sap_until = {"A"}
        g.vex_until = {"A": 2, "B": 3}
        g.frame = (a, p, "foe")
        self.assertEqual(g.advantage("foe/save"), (False, False))
        self.assertEqual(g.advantage("foe/hit"), (False, True))
        self.assertEqual(g.advantage("foe/hit"), (False, False))
        g.sap_until.add("A")
        g.round_turn(0)
        self.assertFalse(g.sap_until)
        self.assertEqual(g.vex_until, {"B": 3})
        self.assertEqual(p.study, (("B", 3),))
        g.frame = (p, a, "attack/1")
        g.resolving = {}
        self.assertEqual(g.advantage("attack/1/hit"), (False, False))
        g.frame = (p, NS(i="B"), "attack/2")
        self.assertEqual(g.advantage("attack/2/hit", False, True), (True, True))
        self.assertFalse(g.vex_until)

    def test_kept_unknowns_and_equal_openings(self):
        giant = [[1, 0, 0, 1, 0, 0, 3]] * 2
        stopped = [2, 0, 1, 0, 0, 0, 2, 1, 1, 12, 0]
        arrived = [2, 0, 1, 1, 0, 0, 2, 1, 1, 12, 0]
        a = tally.readback([(-1, giant), (0, stopped)])
        b = tally.readback([(-1, giant), *((i, arrived) for i in range(8))])
        self.assertEqual(a["lower"], b["lower"])
        self.assertEqual((a["pending"], a["upper"]), (8, 96))
        with self.assertRaises(ValueError):
            tally.readback([(-1, giant), (0, arrived)])


class Public(unittest.TestCase):
    def test_payments(self):
        self.assertEqual(cohorts.steel_cost(), (3500, 300))
        self.assertEqual(digest(evidence.rules.stamps()), cohorts.RULES)

    def test_rebuild(self):
        report = json.loads((SOURCE / "summary.json").read_bytes())
        rates = report.pop("timing")
        self.assertEqual(encode(report), encode(evidence.count(SOURCE)))
        self.assertEqual(display.render(SOURCE), (SOURCE / "compare.html").read_bytes())
        self.assertEqual(report["grid"]["primary"], "square")
        self.assertFalse(report["grid"]["quarantined"])
        self.assertFalse(report["rankEligible"])
        for group in rates["checked"]["cost"].values():
            self.assertEqual(
                group["path_checked"],
                group.get("path_planned", 0) + group.get("path_restored", 0),
            )
            self.assertGreater(group["path_checked"], 0)
        for key, row in report["summary"].items():
            if key.startswith("great/"):
                self.assertGreater(row["actions"]["graze"]["graze"], 0)
                self.assertEqual(row["actions"]["off"].get("graze", 0), 0)
                continue
            self.assertGreater(row["giant"][tally.SIMPLE]["passiveTask"], 0)
            self.assertEqual(row["total"]["protect"]["start"], 572)
            self.assertEqual(
                rates["hot"]["cost"][key]["rows"], rates["cold"]["cost"][key]["rows"]
            )
        self.assertEqual(set(rates), set(evidence.TIMING))
        self.assertEqual(
            len({r["root"] for name, r in rates.items() if name != "parent"}), 1
        )
        self.assertEqual(len({r["version"] for r in rates.values()}), 1)
        for name, stamp in report["files"].items():
            self.assertEqual(checksum(SOURCE / name), stamp)


if __name__ == "__main__":
    SOURCE = (
        Path(sys.argv.pop(1))
        if len(sys.argv) > 1 and Path(sys.argv[1]).is_dir()
        else evidence.DEST
    )
    unittest.main()
