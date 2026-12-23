"""Two independent group checks, a witnessed return, and an indoor service passage."""

import json
import unittest
from collections import Counter
from copy import deepcopy
from fractions import Fraction as F

from strength import patrol_choices as page
from strength.adventure import roving as native
from strength.adventure import roving_alert as alert
from strength.adventure import roving_audit as audit
from strength.adventure import roving_report as report
from strength.adventure import wing_grip as grip
from strength.adventure import wing_turn as wing
from strength.adventure.captive_report import data


class Checks(unittest.TestCase):
    def test_three_causes(self):
        def event(old, new, occupants=()):
            return alert.Occasion(
                "party", "return", 100, "hall", "outpost", old, new, True, occupants
            )

        self.assertEqual(alert.check_sequence([event(5, 6)]), (1, 1, 3))
        self.assertEqual(alert.check_sequence([event(5, 6, ("sentinel",))]), (0, 1, 3))
        self.assertEqual(alert.check_sequence([event(6, 6)]), (1, 1, 2))
        low = event(0, 1)
        self.assertEqual(alert.describe(low)["eachNonempty"], "255/256")
        self.assertEqual(alert.describe(low)["onceNonempty"], "15/16")
        self.assertEqual(
            alert.frequencies(0), dict(none=3, minor=7, legion=5, thayan=1)
        )
        self.assertEqual(alert.frequencies(6), dict(thayan=1, sector=5, special=10))
        self.assertEqual(
            alert.draw(low, 9, 7), alert.draw(event(0, 1, ("relief",)), 9, 7)
        )
        with self.assertRaises(ValueError):
            alert.draw(low, 9, 7, 2)

    def test_separate_clock_and_place(self):
        crossing = alert.Occasion(
            "party", "portal", 15000, "31", "33", 1, 1, True, ("guard",)
        )
        clock = alert.Occasion("reader", "bell", 14412, "hall", "hall", 0, 1, True)
        self.assertEqual(alert.check_sequence([clock, crossing]), (1, 2, 2))
        self.assertEqual(
            alert.check_sequence(
                [alert.Occasion("party", "read", 21, "hall", "hall", 6, 6, True)]
            ),
            (0, 0, 0),
        )
        with self.assertRaises(ValueError):
            alert.check_sequence([crossing, crossing])
        with self.assertRaises(ValueError):
            alert.check_sequence([crossing, clock])

    def test_activation_is_not_arrival(self):
        a = wing.detail(3, [4] * 8, glass=True, busy=("V1-1",))
        self.assertEqual(len(a["ward"]), 3)
        self.assertTrue(all(wing.ROSTER[i] in ("V13", "V11") for i in a["ward"]))
        pool = a["local"] + a["case"] + a["ward"] + sum(a["support"], [])
        self.assertEqual(set(pool), set(wing.ROSTER) - {"V1-1"})
        self.assertEqual(len(pool), 11)
        self.assertEqual(len(a["support"]), 1)
        self.assertEqual(wing.detail(None, [], glass=True)["case"], ["V9-1", "V9-2"])

    def test_grip(self):
        grip.validate()
        a = dict(dex=3, saves=[2, 3], skill=5)
        self.assertEqual(wing.race(3)["ahead"], F(229, 400))
        self.assertEqual(grip.chance(a, 0, False, True), (1, F(4, 5)))
        self.assertEqual(
            grip.chance(a, 1, True, False), grip.chance(a, 2, False, False)
        )
        self.assertGreater(
            grip.chance(a | dict(saves=[2, 5]), 1, True, False)[0],
            grip.chance(a, 1, True, False)[0],
        )
        self.assertEqual(grip.leave(grip.POSTS[0][0], wing.SOUTH[1:]), None)
        with self.assertRaises(ValueError):
            grip.validate((grip.POSTS[0], grip.POSTS[0]))
        with self.assertRaises(ValueError):
            wing.movement(((1, 1), (1, 3)))


class Replays(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = report.verify()
        cls.raw = data(report.PUBLIC / report.TABLES[0])
        cls.sources = native.sources()

    def trial(self, name, match):
        return next(
            v
            for v in (json.loads(x["record"]) for x in self.raw if x["run"] == name)
            if match(v)
        )

    def test_aid_and_unpaid_alternatives(self):
        v = self.trial(
            "triage",
            lambda v: (
                v["q"]["aim"]
                and v["q"]["dispatch"] == "entrance"
                and v["q"]["seed"] == 13
                and v["q"]["level"] == 10
                and v["q"]["detail"]["type"] == "Orc"
            ),
        )
        b = self.sources["entrance", 10, 13]
        self.assertEqual([a["hp"] for a in v["final"]], [35, 11, 25, 22])
        self.assertTrue(v["passed"])
        for mutate in (
            lambda x: x["orders"].pop(0),
            lambda x: x["boundary"][0].update(covering=[]),
            lambda x: x["blasts"][0]["friendly"][0].__setitem__(1, 15),
            lambda x: x["boundary"][1].update(listeners=["wizard"]),
            lambda x: x["receipts"].pop(
                next(
                    i
                    for i, r in enumerate(x["receipts"])
                    if r[1] == "follow-partner" and r[2] == "cross-black"
                )
            ),
        ):
            altered = deepcopy(v)
            mutate(altered)
            with self.assertRaises(ValueError):
                audit.verify(b, altered)

    def test_slot_costs_have_same_openings(self):
        groups = page.bundle()["vault"]
        a, b = [groups["entrance|books|aid|" + k] for k in ("off", "file")]
        self.assertEqual(
            (a["complete"], b["complete"], b["lost"], b["gained"]), (19, 19, 0, 0)
        )
        self.assertEqual(
            (a["usages"], b["usages"], a["fallen"], b["fallen"]), (20, 45, 1, 9)
        )
        self.assertEqual(groups["entrance|opening|aid|off"]["n"], 128)
        self.assertEqual(page.render(), page.PAGE.read_bytes())

    def test_no_zero_fill(self):
        rows = [
            r for r in data(report.PUBLIC / "rolls.csv") if r["garrison"] == "entrance"
        ]
        self.assertEqual(
            Counter(x["vacantStatus"] for x in rows),
            {"pending-table": 17, "partial": 3, "complete": 51, "before-return": 57},
        )
        self.assertEqual(sum(int(x["vacant"]) for x in rows), 50)
        self.assertTrue(
            all(
                x["once"] == x["each"] and x["onceStatus"] == x["eachStatus"]
                for x in rows
            )
        )
        self.assertEqual(
            [int(r["at"]) for r in data(report.PUBLIC / "separate.csv")], [14412, 21774]
        )

    def test_no_implicit_egress(self):
        rows = data(report.PUBLIC / "turns.csv")
        self.assertEqual(len({(r["seed"], r["carrier"]) for r in rows}), 12)
        self.assertTrue(all(r["clean"] == "4/5" for r in rows))
        v = self.trial("wingLocal", lambda v: v["route"]["why"] == "service passage")
        self.assertFalse(v["receipt"])
        v["stone"]["at"] = "street"
        with self.assertRaises(ValueError):
            wing.inspect(v, True)
        self.assertEqual(self.meta[0][1], 1398)


if __name__ == "__main__":
    unittest.main()
