import unittest
from types import SimpleNamespace

from strength import cordon_view
from strength.adventure import cordon_audit as air
from strength.adventure import cordon_care as treatment
from strength.adventure import cordon_report as report
from strength.adventure import cordon_tables as chamber
from strength.adventure import grid_policy as grid
from strength.adventure.sortie_results import rows


class Clock(unittest.TestCase):
    def setUp(self):
        self.a = treatment.Aid("Cure Wounds", 1, 0, 5, 4)
        self.b = treatment.Aid("lay", 0, 2, 7, 0)

    def plan(self, now=5, end=30, style="standard", *, safe=True, stable=True):
        return treatment.decide(now, end, [self.a, self.b], style, safe=safe, stable=stable)

    def test_crisis(self):
        self.assertEqual(self.plan(safe=False), ("triage", None))
        self.assertEqual(self.plan(stable=False), ("triage", None))

    def test_wait(self):
        self.assertEqual(self.plan(end=None), ("wait", None))
        self.assertEqual(self.plan(style="wait"), ("wait", None))
        self.assertEqual(self.plan(now=23), ("wait", None))

    def test_time_belongs_to_the_trip(self):
        self.assertEqual(self.plan(), (19, self.b))
        self.assertEqual(self.plan(style="early"), (5, self.b))
        self.assertEqual(self.plan(style="tight"), (20, self.b))
        self.assertEqual(self.plan(now=20), (20, self.b))
        self.assertEqual(self.plan(now=21), (21, self.a))
        self.assertEqual(self.plan(now=22), (22, self.a))
        with self.assertRaises(ValueError):
            self.plan(style="known-roll")

    def test_wake_cannot_spend_another_turn(self):
        from strength.adventure.rescue_targets import Casualty

        q = Casualty(10, 10, True)
        q.harm(10)
        q.stabilize()
        field = SimpleNamespace(tick=0, party=[SimpleNamespace(life=q)])
        due = {0: 600}
        treatment.wake(field, due, 599)
        self.assertEqual(q.hp, 0)
        treatment.wake(field, due, 600)
        self.assertEqual(q.hp, 1)
        self.assertEqual(due, {})
        with self.assertRaises(ValueError):
            treatment.wake(field, due, 590)


class Approach(unittest.TestCase):
    def test_no_pursuit_teleport(self):
        for m, c in (("square", 35), ("alternating", 40)):
            self.assertEqual(air.check_route(m, {"start": 0, "place": 7, "cost": c}, 0), 7)
            with self.assertRaises(grid.RangeConflict):
                air.check_route(m, {"start": 0, "place": 16, "cost": 40}, 0)
            with self.assertRaises(grid.RangeConflict):
                air.check_route(m, {"start": 7, "place": 8, "cost": 5}, 6)

    def test_visibility(self):
        positions = ["11a", "passage-13", "13", "11c"]
        for m in grid.MODES:
            self.assertEqual(air.visible(m, 7, positions, True), {"wizard": 10})
            self.assertEqual(air.visible(m, 15, positions, True), {})
            self.assertEqual(air.visible(m, 16, positions, True), {"rogue": 10})
            self.assertEqual(air.visible(m, 16, positions, False), {})

    def test_the_old_trigger_is_not_an_armed_action(self):
        r = {"witness": "abc", "mask": "Y??", "low": 85, "high": 200}
        self.assertEqual(chamber.narrow(r, dict(r)), (0, 0))
        self.assertEqual(chamber.narrow(r, {**r, "witness": "changed"}), (-115, 115))
        with self.assertRaises(ValueError):
            chamber.narrow(r, {**r, "mask": "YY?"})

    def test_flight_needs_a_receipt(self):
        b = {
            "q": {"returnAt": "call"},
            "prefix": {"response": {}},
            "orders": [[2, "warlock", "a1", "relay-north", "warlock", 5]],
            "reactions": [],
            "paid": [],
            "effects": [{"type": "pc-turn", "id": "warlock", "round": 2, "room": "13"}],
        }
        with self.assertRaises(ValueError):
            air.verify_relay(b)
        b["orders"][0][1] = "wizard"
        b["orders"][0][4] = "cleric"
        b["effects"][0]["id"] = "wizard"
        b["withdrawal"] = {"arrivals": []}
        b["reactions"] = [["a1", "Dimension Door", "countered", "wizard", 12]]
        air.verify_relay(b)
        b["paid"] = [["a1", "wizard", 12, 5, "Dimension Door"]]
        with self.assertRaises(ValueError):
            air.verify_relay(b)

    def test_spent_fireball(self):
        record = {"q": {"seed": 20, "volley": "spells"}}
        m = {"spell": "Fireball", "i": 0, "react": [], "cancelled": False, "id": "rogue"}
        with self.assertRaises(ValueError):
            air.audit_attack(record, {"turn": 3}, m, [[0, 0, 0]], set())

    def test_no_reactions_from_the_future(self):
        m = {"spell": "Fire Ray", "i": 0, "id": "rogue", "react": [["rogue", "Uncanny Dodge", 0]]}
        with self.assertRaises(ValueError):
            air.audit_attack({"q": {"seed": 4}}, {"turn": 1}, m, [[0, 0, 0]], {"rogue"})

    def test_no_late_credit(self):
        b = {
            "goal": {
                "local": {"sites": ["11a"] * 4},
                "team": [[1, False, False]] * 4,
                "disabled": True,
                "mageFree": True,
            },
            "prefix": {"response": {"loss": {"at": 12}}},
            "epoch": 0,
            "air": {"crossed": {"at": 30}},
        }
        self.assertEqual(chamber.mask(b), "Y?-")
        b["air"]["crossed"]["at"] = 24
        self.assertEqual(chamber.mask(b), "YY-")
        b["air"]["crossed"] = None
        b["goal"]["team"][0] = [0, True, False]
        self.assertEqual(chamber.mask(b), "Y--")


class Published(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.note = report.public()
        cls.teams = rows(report.PUBLIC / "teams.csv")
        cls.time = rows(report.PUBLIC / "time.csv")
        cls.directions = rows(report.PUBLIC / "direction.csv")

    def group(self, p, who="Cleric", gate="one"):
        a = [
            r
            for r in self.teams
            if r["mode"] == "square" and r["gate"] == gate and r["who"] == who and r["plan"] == p
        ]
        self.assertEqual({x["sample"] for x in a}, {"prior", "repeat"})
        return {k: sum(int(x[k]) for x in a) for k in (*chamber.COLUMNS, "n")}

    def test_sources(self):
        self.assertFalse(self.note["rankEligible"])
        pins = report.verify()
        self.assertEqual(pins["runs"], self.note["chamber"]["files"])
        self.assertEqual(self.note["clock"], pins["clock"])
        self.assertEqual(self.note["chamber"]["grid"], self.note["stationGrid"]["selection"])
        self.assertEqual(self.note["chamber"]["grid"], {"primary": "square", "quarantined": {}})
        self.assertEqual(sum(self.note["chamber"]["counts"].values()), 17100)

    def test_exact(self):
        self.assertEqual(self.note["clock"]["combinations"], 7564)
        self.assertEqual(len(rows(report.PUBLIC / "station.csv.gz")), 548 * 68)
        for r in self.time:
            self.assertEqual(int(r["n"]), 547 * 572)
            self.assertLessEqual(float(r["slots"]), float(r["paid"]))
            if r["hours"] == "0":
                self.assertEqual(r["plan"], "standard")
                self.assertEqual(float(r["paid"]), 0)
                self.assertEqual(r["met"], r["previous"])
        matched = [
            r for r in self.time if r["mode"] == "square" and r["hours"] == "2" and r["rolls"] == "retained"
        ]
        t = {r["plan"]: r for r in matched}
        self.assertEqual([float(t[k]["slots"]) for k in ("early", "standard", "wait")], [69, 8, 0])
        self.assertEqual(float(t["standard"]["met"]) - float(t["wait"]["met"]), 8)

    def test_no_late_treatment(self):
        for r in rows(report.PUBLIC / "treatment.csv.gz"):
            if int(r["cast"]) >= 0:
                self.assertEqual(r["met"], "1")
                self.assertEqual(int(r["finish"]), int(r["cast"]) + 1)
                if r["plan"] == "standard":
                    self.assertIn(int(r["clear"]) + 600 * int(r["hours"]) - int(r["finish"]), (0, 1))
            if r["hours"] == "0":
                self.assertEqual(r["method"], "none")

    def test_prior_footprint(self):
        self.assertEqual(len(rows(report.PUBLIC / "bridge.csv.gz")), 610)
        self.assertEqual(len(rows(report.PUBLIC / "before.csv.gz")), 1410)
        self.assertEqual(len(rows(report.PUBLIC / "cases.csv.gz")), 27648)
        self.assertEqual(len(self.teams), 432)
        for r in self.teams:
            self.assertEqual(int(r["n"]), 64)
            self.assertEqual(sum(int(r[k]) for k in ("dead", "standing", "down")), 4 * int(r["entered"]))
            self.assertLessEqual(int(r["low"]), int(r["high"]))
            self.assertLessEqual(int(r["fifth"]), int(r["escape"]))

    def test_screen_loss(self):
        a = rows(report.PUBLIC / "loss.csv")

        def counts(p, w):
            x = [r for r in a if r["plan"] == p and r["who"] == w and r["mode"] == "square"]
            return [sum(int(r[k]) for r in x) for k in ("n", "pillar", "suppress", "dead", "deadScout")]

        self.assertEqual(counts("guard", "Cleric"), [295, 222, 191, 16, 0])
        self.assertEqual(counts("search", "Cleric"), [295, 222, 191, 35, 20])
        self.assertEqual(counts("search", "Ref"), [410, 155, 126, 568, 17])

    def test_resource_trade(self):
        c = self.group("plain")
        f = self.group("save")
        ref = self.group("plain", "Ref")
        r = self.group("save", "Ref")
        self.assertEqual([x["pillar"] for x in (c, f, ref, r)], [104, 90, 69, 27])
        self.assertEqual(self.group("call")["fifth"], 5)
        self.assertEqual(self.group("call")["later"], 15)
        self.assertEqual(self.group("call")["wizLeft"], 67)
        self.assertEqual(self.group("call")["lockLeft"], 29)

    def test_ref_can_change_roles(self):
        a = [r for r in rows(report.PUBLIC / "countered.csv") if r["mode"] == "square"]
        self.assertEqual(len(a), 43)
        self.assertTrue(all(int(x["refInterrupted"]) and not int(x["refPaid"]) for x in a))
        self.assertEqual(sum(int(x["clericPaid"]) for x in a), 42)
        for choice, n in (("plain", 152), ("wave", 112), ("bare", 144), ("pray", 61)):
            self.assertEqual(self.group(choice, "Ref")["dead"], n)
        self.assertEqual(self.group("defer")["dead"], 95)

    def test_prior_resources(self):
        a = rows(report.PUBLIC / "resources.csv.gz")
        self.assertEqual(len(a), 6656)
        for r in a:
            if not int(r["entered"]):
                continue
            if r["plan"] in ("rite", "signal", "funded"):
                self.assertEqual(int(r["riteEnd"]) - int(r["riteAt"]), 60)
                self.assertEqual(int(r["regained"]), 2)
                self.assertEqual(int(r["pactEntry"]), 3)
            if r["plan"] == "bare":
                self.assertEqual(int(r["dice"]), 0)
            self.assertLessEqual(int(r["dice"]), 68)
            if r["method"] == "wish":
                self.assertEqual(r["wizardNinth"], "0")
            if r["method"] == "intervention":
                self.assertEqual(r["clericNinth"], "1")

    def test_ambiguity(self):
        self.assertEqual(len(self.directions), 816)
        self.assertEqual(self.note["directions"], {"total": 816, "opposite": 49, "both": 20})
        per = rows(report.PUBLIC / "matched.csv")
        self.assertEqual(len(per), 102)
        self.assertEqual(sum(int(x["netLow"]) > 0 for x in per), 12)
        self.assertEqual(sum(int(x["netHigh"]) < 0 for x in per), 10)
        self.assertEqual(sum(int(x["netLow"]) == int(x["netHigh"]) == 0 for x in per), 12)

    def test_view(self):
        self.assertEqual(cordon_view.render(), cordon_view.PAGE.read_bytes())
