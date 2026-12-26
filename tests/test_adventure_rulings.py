"""Regression cases for incomplete rulings and paired receipts. No score writer."""

import json
import unittest
from copy import deepcopy

from strength.adventure import grid_policy as grid
from strength.adventure import museum_egress as parent
from strength.adventure import ruling_alert as alert
from strength.adventure import ruling_audit as audit
from strength.adventure import ruling_batch as batch
from strength.adventure import ruling_duct as duct
from strength.adventure import ruling_examples as cases
from strength.adventure import ruling_flight as air
from strength.adventure import ruling_report as report
from strength.adventure import ruling_retry as retry
from strength.adventure import ruling_seat as seat
from strength.adventure.captive_report import data


class Rules(unittest.TestCase):
    def test_different_sources(self):
        a = cases.verify()
        self.assertEqual(
            sum(
                sum(x[z] for z in ("approach", "administer", "patient-bottle"))
                for x in a["1A"]
            ),
            471,
        )
        self.assertEqual(a["1A"][0]["approach"], 4)
        self.assertEqual(a["1A"][1]["self"], 3)
        self.assertEqual(a["2E"], {"openings": 128, "sprints": 84})
        self.assertEqual(a["3A"]["needsProbe"], 5)

    def test_drink_is_not_administration(self):
        row = next(
            json.loads(r["events"])
            for r in data(cases.WORK / cases.LOGS[0])
            if "aid-move" in r["events"] and "aid-used" in r["events"]
        )
        self.assertEqual(cases.administer(row), "approach")
        for key, prop, value in [
            ("aid-move", "paid", 0),
            ("aid-used", "dist", 10),
            ("aid-used", "amount", 99),
            ("aid-opportunity", "bonus", False),
        ]:
            v = deepcopy(row)
            for e in v["calls"]:
                if e["type"] == key:
                    e[prop] = value
            with self.assertRaises(ValueError):
                cases.administer(v)

    def test_two_dashes_need_different_payments(self):
        row = next(
            json.loads(r["payload"])
            for r in data(cases.WORK / cases.LOGS[2])
            if r["group"] == "token" and "cunning-dash" in r["payload"]
        )
        self.assertTrue(cases.retrieve(row))
        next(e for e in row["retrievals"] if e[2] == "cunning-dash")[3] = "main"
        with self.assertRaises(ValueError):
            cases.retrieve(row)

    def test_knowledge_does_not_open_a_lock(self):
        rows = data(cases.WORK / cases.LOGS[-1])
        next(x for x in rows if x["latch"] == "locked" and x["kind"] == "probe")[
            "delivered"
        ] = "1"
        with self.assertRaises(ValueError):
            cases.casks(rows)


class Air(unittest.TestCase):
    def test_ordered_information(self):
        turn = ["wizard", "west", "aisle", "owl"]
        self.assertTrue(alert.before(turn, "explicit"))
        self.assertTrue(alert.before(turn[1:] + turn[:1], "explicit"))
        for reason in ("muffled", "confirmed"):
            self.assertFalse(alert.before(turn, reason))
        self.assertFalse(alert.before(["wizard", "aisle", "west", "owl"], "explicit"))
        self.assertFalse(alert.before(["wizard", "west", "owl", "aisle"], "explicit"))
        self.assertTrue(retry.signal(["wizard", "west", "owl", "aisle"]))

    def test_duct_geometry(self):
        self.assertIsNone(duct.surface((1, 4, 0))[-1])
        self.assertIsNone(duct.surface((-2, 2, 0))[-1])
        self.assertEqual(duct.surface((-2, 6, 0))[-1], 5)
        self.assertEqual(duct.spot("east", "move", True)["distance"], 25)
        self.assertEqual(duct.spot("east", "yield", True)["distance"], 20)
        self.assertEqual(duct.spot("west", "yield", True)["after"], 5)
        self.assertEqual(duct.second(False), duct.second(True))

    def test_action_and_rolls(self):
        seed = 29122310
        i = next(
            k
            for k in range(128)
            if air.contest(seed, k, air.PLANS["high-ward"], False)["stop"] == "street"
        )
        v = air.contest(seed, i, air.PLANS["high-ward"], False)
        key = seed, i, "high-ward"
        audit.movement("square", key, v)
        shot = next(r for r in v["events"] if r[1] == "spear" and r[2] == "aisle")
        self.assertEqual((shot[6], len(shot[7]), shot[9]), (25, 2, 14))
        shot[7].pop()
        with self.assertRaises(ValueError):
            audit.movement("square", key, v)
        v = air.contest(seed, i, air.PLANS["high-ward"], False)
        next(e for e in v["events"] if e[1] == "move")[4] = 120
        with self.assertRaises(ValueError):
            audit.movement("square", key, v)

    def test_unavailable_not_zero(self):
        v = air.contest(1, 0, air.PLANS["blocked"], False)
        self.assertIsNone(v["at"])
        self.assertFalse(v["events"])
        self.assertEqual(v["stop"], "need-another-carrier")

    def test_no_more_spears(self):
        seed = 29122310
        samples = []
        for i in range(128):
            method = (
                "warn-both"
                if alert.before(air.flight.initiative(seed, i), "explicit")
                else "high-double-ward"
            )
            r = retry.delay(seed, i, False, method)
            if r and r["stop"] == "second-attempt-pending":
                for reaction in ("press", "hold"):
                    v = retry.delay(seed, i, False, method, reaction)
                    self.assertEqual(v["events"][: len(r["events"])], r["events"])
                    spears = [e[2] for e in v["events"] if e[1] == "spear"]
                    self.assertEqual(len(set(spears)), len(spears))
                    self.assertNotEqual(v["stop"], "second-attempt-pending")
                    samples.append(v)
        self.assertEqual(len(samples), 26)


class Paired(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = report.verify()
        cls.rows = data(report.PUBLIC / "cases.csv.gz")
        cls.bodies = data(report.PUBLIC / "bodies.csv.gz")
        src = json.loads((parent.PUBLIC / "evidence.json").read_bytes())
        cls.cards, cls.spell = src["roles"], src["spell"]

    def test_no_credit_to_the_wrong_seat(self):
        self.assertEqual(len(self.rows), 33432)
        openings = data(report.PUBLIC / "openings.csv")
        self.assertTrue(all(r["rogueOnly"] == r["refOnly"] == "0" for r in openings))
        self.assertTrue(
            all(
                r["receipt"] == ""
                for r in self.rows
                if r["option"] in ("unidentified", "nobody")
            )
        )
        teams = data(report.PUBLIC / "teams.csv")
        for m, ref in zip(grid.MODES, [157, 161], strict=True):
            selected = [r for r in teams if r["mode"] == m]
            self.assertEqual(
                [
                    sum(int(r[k]) for r in selected)
                    for k in (
                        "pairs",
                        "ref",
                        "walk",
                        "flight",
                        "strict",
                        "press",
                        "hold",
                        "heldUp",
                    )
                ],
                [1024, ref, ref, 359, 146, 155, 166, 81],
            )
            self.assertTrue(all(int(r["flight"]) > int(r["ref"]) for r in selected))

    def test_study_windows(self):
        rest = data(report.PUBLIC / "rest.csv")
        self.assertEqual(len(rest), 576)
        for r in rest:
            self.assertEqual(
                int(r["recovered"]), int(r["window"] in ("study", "spare", "last"))
            )
            self.assertEqual(int(r["slots"]), 2 - int(r["paid"]) + int(r["recovered"]))

    def test_forgery(self):
        x = next(r for r in self.rows if r["kind"] == "seat" and r["receipt"] == "75")
        q = seat.launch(
            next(c for c in seat.candidates() if c["seed"] == int(x["seed"])),
            int(x["repeat"]),
            x["mode"] == "alternating",
            self.cards,
            self.spell,
        )
        v = json.loads(self.bodies[int(x["body"])]["payload"]) | {"q": q}

        def check(r):
            return audit.validate(q, r, self.cards, report.DRIVER["study"])

        self.assertEqual(check(v), "recipient")
        for key in ("ward", "spellbook", "slot", "delivery", "total", "posted"):
            w = deepcopy(v)
            g = w["gate"]
            if key == "ward":
                g["admission"]["payment"].pop()
            if key == "spellbook":
                g["study"]["book"]["holder"] = "one"
            if key == "slot":
                w["body"][0][3][0] += 1
            if key == "delivery":
                w["transitions"].pop()
            if key == "total":
                w["award"]["free"] = 25
            if key == "posted":
                g["watch"][0]["at"] = "gallery"
            with self.subTest(key=key), self.assertRaises(ValueError):
                check(w)

    def test_fourth_seat_is_paired(self):
        data_by_turn = {}
        for r in self.rows:
            if r["kind"] == "walk":
                d = data_by_turn.setdefault((r["seed"], r["mode"], r["repeat"]), {})
                d[r["seat"]] = r["receipt"]
        self.assertEqual(len(data_by_turn), 2 * 8 * batch.RUNS)
        self.assertTrue(all(v["Wizard"] == v["Ref"] for v in data_by_turn.values()))


if __name__ == "__main__":
    unittest.main()
