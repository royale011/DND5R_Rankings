"""Rebuild all public ledgers. The drill-downs below are deliberately hostile edits."""

import csv
import json
import unittest
from copy import deepcopy
from fractions import Fraction as F

from strength.adventure import attempt_coast as cove
from strength.adventure import attempt_compare as movement
from strength.adventure import attempt_evidence as raw
from strength.adventure import attempt_follow as follow
from strength.adventure import attempt_receipts as cargo
from strength.adventure import attempt_report as report
from strength.adventure import grid_policy as grid


def read(filename):
    with (report.PUBLIC / filename).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


class Records(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.two = read("2D-cases.csv")
        cls.four = read("4A-cases.csv")
        cls.data = report.old.restore(report.PUBLIC)
        cls.index = json.loads((report.PUBLIC / "inputs.json").read_bytes())

    def test_rebuild(self):
        actual = report.render(self.index, self.data)
        self.assertEqual(set(actual), {f.name for f in report.PUBLIC.iterdir()})
        for name, b in actual.items():
            self.assertTrue(b == (report.PUBLIC / name).read_bytes(), name)
        meta = json.loads(actual["summary.json"])
        self.assertTrue(meta["adopted"])
        self.assertFalse(meta["rankEligible"])
        v = meta["controls"]
        self.assertEqual(v["selection"], {"primary": "square", "quarantined": {}})
        self.assertEqual((v["4A"], v["2D"]), (9472, 7680))
        self.assertEqual(len(read("screen.csv")), 46)
        self.assertEqual(v["coverage"]["town"]["deadPartyOpen"], 282)
        self.assertEqual(v["coverage"]["gate"]["observedOnly"], 314)
        self.assertEqual(v["coverage"]["door"]["noActiveWithUnknown"], 6)

    def test_identity(self):
        alter = deepcopy(self.index)
        alter["groups"][0][3] = "0" * 64
        with self.assertRaises(ValueError):
            raw.check(alter, self.data)
        affected = {**self.data}
        affected.pop("alternating-1-after")
        with self.assertRaises(ValueError):
            raw.check(self.index, affected)

    def test_no_award_for_releasing_a_dragon_then_losing_it(self):
        losses = [r for r in self.four if r["diedAfterRelease"] == "1"]
        self.assertTrue(losses)
        self.assertTrue(all(r["dragon"] == "0" for r in losses))
        groups = read("4A-net.csv")
        for route, a, b in (("follow", 930, 1000), ("swift", 4525, 4790)):
            rows = [r for r in groups if r["grid"] == "square" and r["choice"] == route]
            self.assertEqual(sum(int(r["n"]) for r in rows), 128)
            for k, score in (("low", a), ("high", b)):
                self.assertEqual(sum(F(r[k]) * int(r["n"]) for r in rows), score)
        separated = [
            r
            for r in self.four
            if int(r["splitStable"]) and r["state"] == "lost-control"
        ]
        self.assertTrue(separated)
        self.assertTrue(all(int(r["survivalHigh"]) > 0 for r in separated))

    def test_deadline_or_real_loss(self):
        runs = [r for r in self.two if not r["choice"].startswith("pull-")]
        self.assertEqual(sum(int(r["extended"]) for r in runs), 172)
        for reason, count in (
            ("round-limit", 40),
            ("ongoing", 41),
            ("stale-stability", 2),
        ):
            subset = [r for r in runs if r["why"] == reason]
            self.assertEqual(len(subset), count)
            self.assertTrue(all(r["remainingAir"] == "0" for r in subset))
            if reason == "ongoing":
                self.assertTrue(
                    all(int(r["dead"]) > int(r["beforeDeaths"]) for r in subset)
                )
        closures = [r for r in runs if r["state"] == "lost-control"]
        self.assertEqual(len(closures), 406)
        self.assertTrue(
            all(
                r["main"] == "65" and r["active"] == "0" and int(r["survivalHigh"]) > 0
                for r in closures
            )
        )
        pending = [
            r
            for r in runs
            if r["condition"] == "stable" and r["outside"] != "0" and not r["main"]
        ]
        self.assertEqual(len(pending), 1486)
        delivered = [r for r in runs if r["enRoute"] != "0"]
        self.assertEqual(len(delivered), 488)
        self.assertTrue(all(r["main"] == "100" for r in delivered))

    def test_death_stops_and_clock(self):
        rows = self.data["square-0-first"]
        record = next(r for r in rows if follow.cause(r) == "round-limit")
        self.assertEqual(cove.condition(record).state, "unobserved")
        after = deepcopy(
            next(
                r
                for r in self.data["square-0-after"]
                if follow.identifier(r) == follow.identifier(record)
            )
        )
        raw.check_return(record, after)
        after["battle"]["combat"]["tape"][0][0] += 1
        with self.assertRaises(ValueError):
            raw.check_return(record, after)
        first = next(r for r in rows if follow.cause(r) == "ongoing")
        self.assertTrue(follow.air(first["battle"]["combat"])[0])
        v = deepcopy(first["battle"]["combat"])
        next(t for t in v["tape"] if t[2] == "air")[4] = 6
        with self.assertRaises(ValueError):
            follow.air(v)

    def test_return_and_earlier_treatment(self):
        before = next(
            r
            for r in self.data["square-0-first"]
            if r["seed"] == 15634101 and r["battle"]["strategy"] == "clear"
        )
        after = next(r for r in self.data["square-0-village"] if r["seed"] == 15634101)
        cargo.inspect("square", before, after)
        self.assertIsNone(cove.settle(before)[0].settled)
        day, pirates, stop = cove.settle(after)
        self.assertEqual(
            (day.settled, pirates, stop.survival), (100, (100, 100), (50, 75))
        )
        self.assertEqual(cove.medical(after)[1], 1)
        stale = deepcopy(after)
        stale["stopEvidence"]["examined"][0]["prior"][1] = True
        with self.assertRaises(ValueError):
            cove.medical(stale)
        for change in ("offers", "road", "payment", "passenger"):
            v = deepcopy(after)
            if change == "offers":
                v["stopEvidence"]["offers"].pop()
            elif change == "road":
                v["road"][0][2] -= 1
            elif change == "payment":
                v["paid"].pop()
            else:
                v["travel"][-1][2] = "cleric"
            with self.assertRaises(ValueError):
                cargo.inspect("square", before, v)
        unresolved = next(
            r for r in self.data["square-0-village"] if r["seed"] == 12104071
        )
        award, threat, checkpoint = cove.settle(unresolved)
        self.assertEqual(
            (checkpoint.state, award.attempt, threat),
            ("unobserved", (65, 100), (100, 100)),
        )

    def test_actions_must_compete_for_one_turn(self):
        after = next(
            r for r in self.data["square-0-pull"] if r["stopEvidence"]["deferred"]
        )
        prior = next(
            r
            for r in self.data["square-0-first"]
            if follow.identifier(r) == follow.identifier(after)
        )
        movement.inspect("square", prior, after)
        v = deepcopy(after)
        v["reach"]["hand"]["control"]["feet"] += 5
        with self.assertRaises(grid.RangeConflict):
            movement.inspect("square", prior, v)
        v = deepcopy(after)
        v["stopEvidence"]["deferred"]["at"] -= 6
        with self.assertRaises(ValueError):
            movement.inspect("square", prior, v)
        for r in read("decisions.csv"):
            if r["seat"] == "Ref":
                self.assertEqual(r["decisions"], "0")
            elif r["choice"] == "recover-fetch-18":
                self.assertEqual(
                    tuple(
                        int(r[k])
                        for k in ("decisions", "picked", "directAtDecision", "handedIn")
                    ),
                    (53, 43, 10, 1) if r["panel"] == "replication" else (25, 21, 1, 1),
                )
