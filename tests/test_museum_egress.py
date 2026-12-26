"""Separate custody, physical possibility and a completed heist."""

import json
import unittest
from copy import deepcopy
from fractions import Fraction

from strength.adventure import grid_policy
from strength.adventure import museum_arrival as audit
from strength.adventure import museum_attic as attic
from strength.adventure import museum_checks as checks
from strength.adventure import museum_credit as credit
from strength.adventure import museum_egress as archive
from strength.adventure import museum_flight as flight
from strength.adventure import museum_lane as lane
from strength.adventure import museum_lower as down
from strength.adventure import museum_outfit as gear
from strength.adventure.captive_report import data


class Routes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.q = attic.approaches()[0]
        cls.cards = json.loads((archive.PUBLIC / "evidence.json").read_bytes())["roles"]

    def test_real_stock(self):
        a = self.q | dict(subject="Ref", team="learned")
        b = a | dict(subject="Fighter")
        self.assertEqual(gear.budget(a, "class")["cash"], 2300)
        self.assertFalse(gear.budget(a, "class")["kit"])
        self.assertTrue(gear.budget(b, "class")["kit"])
        self.assertFalse(gear.budget(b, "class", True)["kit"])
        self.assertTrue(gear.budget(a, "cash", True)["bought"])
        self.assertEqual(gear.budget(a, "cash", True)["spent"], 3700)
        with self.assertRaises(ValueError):
            gear.roles(a | {"team": "patrol"}, True, self.cards)

    def test_limit(self):
        p = self.cards["Rogue"]
        chance, mean = checks.exact(p, 4)
        self.assertEqual(chance, Fraction(16 * 11 * 12 * 8, 20**4))
        self.assertGreater(mean, 4)
        self.assertLess(checks.exact(p, 42, 3)[0], checks.exact(p)[0])
        for k, v in [("short", "short-line"), ("no-catch", "no-catch")]:
            row = gear.prepare(self.q | dict(subject="Rogue"), 0, self.cards, k, True)
            self.assertEqual(row["status"], v)

    def test_altitude(self):
        for method in ("fly", "vertical", "walk"):
            rows = [
                x
                for x in lane.paths()
                if x["method"] == method
                and x["leg"] == "duct"
                and x["mode"] == "square"
            ]
            self.assertEqual([r["height"] for r in rows], [10])
        for alt in (True, False):
            edges = lane.roof(True)
            lane.verify(edges, alt, True)
            with self.assertRaises(grid_policy.RangeConflict):
                lane.verify(edges[1:], alt, True)
            with self.assertRaises(ValueError):
                lane.verify(edges[:-1], alt, True)
        self.assertEqual(lane.span((-2, 2, 0), (-1, 6, 2)), 20)
        self.assertEqual(lane.span((-2, 2, 0), (-1, 6, 2), True), 25)
        self.assertEqual(lane.span((-1, 3, 0), (-1, 6, 2), True), 20)

    def test_guards_do_not_move_on_future_information(self):
        outcomes = [flight.contest(self.q, j, self.cards, "appear") for j in range(128)]
        self.assertTrue(any(r["stop"] == "street" for r in outcomes))
        for j, run in enumerate(outcomes):
            order = run["order"]
            offset = (order.index("west") - order.index("wizard")) % 4
            acted = offset < (order.index("owl") - order.index("wizard")) % 4
            self.assertEqual(acted, any(e[1] == "watch-stand" for e in run["events"]))
            heavy = flight.contest(self.q, j, self.cards, "care")
            self.assertEqual("emerge" in run["reached"], "emerge" in heavy["reached"])
            self.assertEqual(heavy["order"], order)
        ready = flight.contest(self.q, 0, self.cards, "ready")
        self.assertFalse(any(e[1] == "watch-stand" for e in ready["events"]))
        self.assertTrue(
            any(e[:2] == [7500, "return-in-passage"] for e in ready["events"])
        )

    def test_no_double_deployment(self):
        p = self.q | dict(team="learned", subject="Rogue", rotate=True)
        self.assertEqual(gear.roles(p, False, self.cards), ("examined", "three", "two"))
        self.assertNotEqual(
            gear.roles(p, True, self.cards)[0], gear.roles(p, True, self.cards)[1]
        )

    def test_no_alarm_is_not_no_net(self):
        p = self.cards["Rogue"]
        a = down.check(self.q, 0, p, "front", alarmPass=True)
        self.assertFalse(a["alerts"])
        self.assertIn("plate", [r[1] for r in a["events"]])
        self.assertNotIn(
            "plate",
            [
                r[1]
                for r in down.check(self.q, 0, p, "front", priorSearch=True)["events"]
            ],
        )
        self.assertIsNone(a["score"])
        self.assertEqual(
            down.check(self.q, 0, p, "loading", kit=False)["status"], "no-kit"
        )
        self.assertEqual(len(list(down.geometry())), 12)


class Delivery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = archive.verify()
        cls.book = json.loads((archive.PUBLIC / "evidence.json").read_bytes())
        cls.saved = [
            (t["group"], json.loads(t["payload"]))
            for t in data(archive.PUBLIC / "native.csv.gz")
        ]

    def test_previous_window(self):
        self.assertEqual(self.tables[0][1], 1166)
        group = [v for tag, v in self.saved if tag == "credit"]
        self.assertEqual(sum(v["awarded"]["handoff"] == 75 for v in group), 192)
        self.assertTrue(
            all(
                v["awarded"]["free"] is None and v["awarded"]["total"] is None
                for v in group
            )
        )
        v = next(v for v in group if v["receipt"])
        old = next(x for x in credit.former() if x["q"] == v["q"])
        v = deepcopy(v)
        v["awarded"]["free"] = 25
        with self.assertRaises(ValueError):
            credit.verify(old, v)

    def test_real_receiver(self):
        group = [v for tag, v in self.saved if tag == "attic"]
        self.assertEqual(len(group), 714)
        self.assertTrue(
            all(not v["award"]["total"] and v["award"]["free"] is None for v in group)
        )
        self.assertEqual(sum(v["award"]["handoff"] == 75 for v in group), 116)
        self.assertEqual(
            sum("control" in v["q"] and v["award"]["handoff"] is None for v in group),
            10,
        )
        good = next(
            x for x in group if x["award"]["handoff"] and x["q"]["expedition"]["bird"]
        )
        for bad in (
            lambda x: x["transitions"].pop(-2),
            lambda x: x["box"].update(holder="one"),
            lambda x: x["gate"].update(clearance=False),
            lambda x: x["q"]["expedition"]["casting"].update(consumed=0),
            lambda x: x["gate"]["hook"].update(at="street"),
            lambda x: x["award"].update(total=75),
        ):
            v = deepcopy(good)
            bad(v)
            with self.assertRaises(ValueError):
                audit.check(v["q"], v, self.book["roles"], self.book["spell"])

    def test_ledger_and_survival(self):
        v = next(
            v
            for tag, v in self.saved
            if tag == "attic" and v["q"]["expedition"]["stop"] == "dropped-in-V13"
        )
        self.assertEqual(v["stone"]["at"], "gallery")
        self.assertEqual(v["gate"]["owl"]["at"], "vanished")
        self.assertIsNone(v["stone"]["holder"])
        self.assertIsNone(v["award"]["handoff"])
        s = deepcopy(self.book["spell"])
        self.assertEqual(gear.ritual(s)["slots"], [2, 2])
        next(v for v in s["rows"] if v["key"] == "bad-value")["pet"] = True
        with self.assertRaises(ValueError):
            gear.ritual(s)

    def test_uncommitted_is_not_a_failed_score(self):
        groups = {
            (x["method"], x["stock"], x["seat"]): x
            for x in data(archive.PUBLIC / "conditions.csv")
            if x["team"] == "learned" and x["mode"] == "square" and x["batch"] == "all"
        }
        self.assertEqual(
            {
                groups["appear", "cash", k]["street"]
                for k in ("Rogue", "Fighter", "Ref", "Artificer")
            },
            {"616"},
        )
        self.assertEqual(groups["avoid", "flex-cash", "Rogue"]["street"], "149")
        self.assertEqual(groups["avoid", "flex-cash", "Ref"]["street"], "80")
        self.assertEqual(groups["care", "cash", "Ref"]["street"], "212")
        self.assertEqual(groups["appear", "class", "Ref"]["rig"], "0")
        self.assertEqual(self.book["ruling"], {"primary": "square", "quarantined": {}})


if __name__ == "__main__":
    unittest.main()
