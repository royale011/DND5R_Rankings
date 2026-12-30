"""Regression checks for the four calls. Retain negative and resource-bound cases."""

import json
import lzma
import unittest
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction as F

from strength import soul_choices as page
from strength.adventure import grid_policy as grid
from strength.adventure import soul_checks as audit
from strength.adventure import soul_convoy as move
from strength.adventure import soul_days as days
from strength.adventure import soul_reopen as watch
from strength.adventure import soul_report as ledger
from strength.adventure import soul_ritual as rite
from strength.adventure import soul_scope as scope
from strength.adventure import soul_seats as seat
from strength.adventure import soul_snapshot as snap
from strength.adventure.captive_report import data
from strength.adventure.validation import digest


def trace(module, tag):
    with lzma.open(module.PUBLIC / module.TAPE) as f:
        for line in f:
            name, uid, b = json.loads(line)
            if name == tag:
                yield uid, b


class Cases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.calls = snap.calls()
        docs = dict(trace(ledger, "soul"))
        cls.teams = {
            s: seat.seats(l, v, docs[digest(q)]["summary"])
            for (l, s), (q, v) in cls.calls.items()
        }

    def test_caller(self):
        self.assertEqual(len(self.teams), 4)
        for n, r in self.teams.items():
            self.assertFalse(r["cleric"].ready)
            self.assertEqual(r["wizard"].trained, True)
            self.assertEqual(r["warlock"].ready, n != 310021)
            self.assertTrue(r["cleric"].guidance)
            self.assertEqual((r["wizard"].strength, r["wizard"].limit), (8, 12000))
            self.assertEqual(r["cleric"].gear, 6614)

    def test_paid_route(self):
        for t in self.teams.values():
            a = move.choose(t, move.CASES["strict"])
            self.assertTrue(a["reached"])
            self.assertFalse(a["delivered"])
            self.assertEqual(a["total"], 23224)
            with self.assertRaises(ValueError):
                move.check(t, move.CASES["strict"], a | {"delivered": True})
            self.assertIsNone(move.choose(t, move.CASES["no-cache"]))
            self.assertTrue(move.choose(t, move.CASES["lift"])["delivered"])
            self.assertFalse(move.choose(t, move.CASES["gear-only"])["delivered"])

    def test_capacity_and_equipment(self):
        team = self.teams[23]
        for n, ok in ((11100, True), (11101, False)):
            self.assertEqual(move.choose(team, move.Policy(body=n))["delivered"], ok)
        slots = dict(trace(ledger, "soul"))
        q, v = self.calls[9, 23]
        other = seat.seats(9, v, slots[digest(q)]["summary"], "wizard")
        a = move.choose(other, move.Policy())
        self.assertEqual((a["cls"], a["total"], a["delivered"]), ("Ref", 17900, True))
        self.assertFalse(other["wizard"].trained)
        self.assertEqual(other["wizard"].slots, ())
        self.assertFalse(move.choose(other, move.Policy(body=17101))["delivered"])

    def test_no_free_goat(self):
        team = self.teams[310021]
        for tag in ("goat-no-rope", "goat-short", "goat-hand", "key-4"):
            self.assertFalse(move.choose(team, move.CASES[tag])["delivered"])
        base = move.CASES["goat"]
        a = move.choose(team, base)
        self.assertEqual(
            (a["casting"], a["total"], a["capacity"]), ("wizard", 16300, 16500)
        )
        self.assertFalse(move.choose(team, replace(base, incense=999))["delivered"])
        self.assertFalse(
            move.choose(
                team | {"wizard": replace(team["wizard"], familiar=False)}, base
            )["delivered"]
        )
        with self.assertRaises(ValueError):
            move.check(team, base, a | {"total": 15800})

    def test_help_and_slots(self):
        self.assertEqual(rite.odds(9, True, True), F(157, 160))
        self.assertEqual(rite.odds(1, True, False), F(231, 400))
        self.assertEqual(rite.odds(1, False, False), F(7, 20))
        self.assertEqual(rite.odds(9, False, True), F(7, 8))
        team = self.teams[23]
        for style in ("missing-scroll", "not-returned", "short-window", "outside"):
            self.assertEqual(rite.simulate(team, rite.RULES[style])["chance"], 0)
        self.assertEqual(
            rite.simulate(team, rite.RULES["high-outside"])["chance"], F(157, 160)
        )
        with self.assertRaises(ValueError):
            team["warlock"].pay(3)

    def test_repeat_costs(self):
        team = self.teams[23]
        rule = rite.RULES["pay-again"]
        a = rite.simulate(team, rule)
        self.assertEqual(a["chance"], 1 - F(169, 400) ** 3)
        self.assertEqual(a["expended"], 1 + F(169, 400) + F(169, 400) ** 2)
        self.assertEqual(a["elapsed"], 3600)
        self.assertFalse(a["failedSlots"]["cleric"][2])
        self.assertEqual(a["targetHD"], 9)
        self.assertTrue(all(x["hdIfSuccess"] == 0 for x in a["actions"]))
        rite.audit(team, rule, a)
        a["actions"][0]["helper"] = "cleric"
        with self.assertRaises(ValueError):
            rite.audit(team, rule, a)

    def test_priority_and_recovery(self):
        team = self.teams[23]
        first = rite.simulate(team, rite.RULES["rest"])
        high = rite.simulate(team, rite.RULES["top"])
        self.assertEqual(first["actions"][0]["operator"], "wizard")
        self.assertEqual(high["actions"][0]["operator"], "cleric")
        self.assertEqual(first["failedSlots"]["wizard"][4], 0)
        self.assertEqual(high["failedSlots"]["wizard"][4], 1)
        w = seat.recover(seat.restored(team)["wizard"], (3,))
        with self.assertRaises(ValueError):
            seat.recover(w, (3,))

    def test_conditional_passage(self):
        f = ledger.ferry
        index = {digest(x): x for x in f.cases(self.calls)}
        cases = {}
        for stamp, row in trace(ledger, "ferry"):
            q = index[stamp]
            row["q"] = q
            cases[q["seed"], q["formation"]] = row
        self.assertFalse(audit.crossing(cases[310021, "no-confirmation"])["bound"])
        self.assertFalse(audit.crossing(cases[23, "alone"])["arrived"])
        r = deepcopy(cases[23, "ready"])
        self.assertEqual(audit.crossing(r)["reaction"], 1)
        r["transfer"]["log"] = [
            s for s in r["transfer"]["log"] if s[2] != "prepare-step"
        ]
        with self.assertRaises(ValueError):
            audit.crossing(r)
        team = deepcopy(cases[23, "partner"])
        team["transfer"]["keys"] = []
        with self.assertRaises(ValueError):
            audit.crossing(team)

    def test_observation(self):
        data0 = data(ledger.PUBLIC / "ritual-net.csv")
        w = {r["choice"]: r for r in data0 if r["removed"] == "wizard"}
        self.assertEqual(F(w["care"]["delta"]), F(323, 1600))
        self.assertEqual(w["exhaust"]["change"], "opposite-up")
        self.assertLess(F(w["exhaust"]["delta"]), F(w["care"]["delta"]))
        self.assertGreater(F(w["exhaust"]["party"]), F(w["care"]["party"]))
        self.assertEqual(F(w["prepared"]["party"]), F(157, 160))
        self.assertEqual(F(w["first"]["party"]), F(w["care"]["party"]))
        self.assertGreater(F(w["first"]["delta"]), F(w["care"]["delta"]))

    def test_ritual_replay(self):
        self.assertEqual(sum(ledger.verify().values()), 152)
        weighted = data(ledger.PUBLIC / "weighted.csv")
        self.assertEqual(len(weighted), 12)
        self.assertTrue(
            all(r["full"] == "1" and r["delivered"] == "1" for r in weighted)
        )
        self.assertTrue(any(r["released"] == "0" for r in weighted))


class Court(unittest.TestCase):
    def test_grid_fault_is_whole(self):
        pair = {m: {"ok": True, "bad": m != "square"} for m in grid.MODES}
        self.assertEqual(
            grid.choose(pair, lambda m, k, v: grid.consistent(v, k))["primary"],
            "alternating",
        )
        pair["alternating"]["bad"] = False
        with self.assertRaises(grid.RangeConflict):
            grid.choose(pair, lambda m, k, v: grid.consistent(v, k))

    def test_geometry(self):
        examples = trace(scope, "scope")
        v = next(
            row
            for _, row in examples
            if any(hit["aim"] in scope.POINTS for hit in row["aims"])
        )
        v["q"] = {"lane": "square"}
        aim = next(hit for hit in v["aims"] if hit["aim"] in scope.POINTS)
        aim["team"][0][3] = 0
        with self.assertRaises(grid.RangeConflict):
            scope.inspect(v, "square")

    def test_troll(self):
        r = next(
            row
            for _, row in trace(scope, "heat")
            if any(
                hit["kind"] == "burn-check" and hit["known"]
                for hit in row["observations"]
            )
        )
        r["q"] = {"lane": "square"}
        r["observations"] = [
            x for x in r["observations"] if x["kind"] != "closes-wounds"
        ]
        with self.assertRaises(ValueError):
            scope.inspect(r, "square")

    def test_stone(self):
        self.assertEqual(watch.verify(), {"late-watch": 256, "strict-watch": 256})
        calls = data(watch.PUBLIC / "responses.csv")
        for mode in ("square", "alternating"):
            example = [
                x
                for x in calls
                if x["mode"] == mode and x["level"] == "10" and x["seed"] == "310016"
            ]
            self.assertTrue(
                any(
                    x["when"] == x["healAt"] == "102" and x["healed"] == "warlock"
                    for x in example
                )
            )
        cases = data(watch.PUBLIC / "checkpoints.csv.gz")
        self.assertTrue(
            all(
                x["priorFull"] == x["full"] and x["priorDead"] == x["dead"]
                for x in cases
                if x["witness"] == "0"
            )
        )

    def test_coverage(self):
        self.assertEqual(sum(scope.verify().values()), 1266)
        self.assertEqual(sum(days.verify().values()), 850)
        decisions = data(days.PUBLIC / "matches.csv.gz")
        self.assertEqual(len(decisions), 1536)
        for row in decisions:
            if not int(row["ready"]):
                self.assertFalse(int(row["full"]))
                self.assertFalse(row["returnStamp"])
        self.assertEqual(page.PAGE.read_bytes(), page.render())
