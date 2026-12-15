"""The public controls separate a real withdrawal from missing route coverage."""

import csv
import json
import unittest
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction as F

from strength.adventure import attempt_resolution as decision
from strength.adventure import attempt_score as score
from strength.adventure import backup_audit as audit
from strength.adventure import backup_pairs as pairs
from strength.adventure import backup_report as report
from strength.adventure import grid_policy as grid

names = ("a", "b", "c", "d")
team = tuple(score.Member(n, "exterior", 1, False, False, True, True) for n in names)
live = score.Checkpoint(40, names, team, True, False, False, False, False, None)
down = replace(
    live,
    members=tuple(score.Member(n, "room", 0, False, True, False, False) for n in names),
)
complete = score.Goal(1, 1, False)
future = score.Goal(0, 1, True)


def decide(fact, stop=live):
    return decision.resolve(
        "2D", {"rescues": decision.Fact(complete, "all safe"), "vane": fact}, stop
    )


class Decisions(unittest.TestCase):
    def test_five_distinct_dispositions(self):
        for why, goal, state, score0 in (
            ("met", decision.Fact(complete, "installed"), live, 100),
            ("failed", decision.Fact(future, "held by defenders"), down, 65),
            (
                "failed",
                decision.Fact(score.Goal(0, 0, False), "time elapsed", final_at=40),
                live,
                65,
            ),
            (
                "withdrew",
                decision.Fact(future, "returned together", exit_at=30),
                live,
                65,
            ),
            (
                "missing",
                decision.Fact(future, "occluded", gap="uncovered passage"),
                live,
                None,
            ),
            (
                "open",
                decision.Fact(future, "reserved", continuation="another caster"),
                live,
                None,
            ),
        ):
            award, states = decide(goal, state)
            self.assertEqual(states, {"rescues": "met", "vane": why})
            self.assertEqual(award.settled, score0)
            self.assertEqual(award.attempt[0], score0 or 65)

    def test_active_courier_and_unobserved_alternative(self):
        stop = replace(down, effects=True)
        x, _ = decide(decision.Fact(future, "paid trip"), stop)
        self.assertIsNone(x.settled)
        for fact in [
            decision.Fact(future, "gap", gap="unimplemented"),
            decision.Fact(
                score.Goal(0, 1, False), "may arrive", continuation="villagers"
            ),
        ]:
            result, _ = decide(fact, down)
            self.assertEqual(result.attempt, (65, 100))
        self.assertEqual(
            decide(decision.Fact(future, "unresolved"), replace(down, gap="cap"))[1][
                "vane"
            ],
            "missing",
        )

    def test_forbid_invented_withdrawal(self):
        for s in (
            down,
            replace(live, gap="coverage"),
            replace(live, wait=True),
            replace(live, ally=None),
            replace(live, effects=True),
            replace(live, relief=True),
        ):
            with self.assertRaises(ValueError):
                decide(decision.Fact(future, "left", exit_at=5), s)
        with self.assertRaises(ValueError):
            decide(decision.Fact(future, "left", exit_at=41))
        with self.assertRaises(ValueError):
            decision.Fact(future, "left", exit_at=5, gap="unobserved")
        with self.assertRaises(ValueError):
            decision.Fact(score.Goal(0, 0, False), "unfinished")
        with self.assertRaises(ValueError):
            decide(decision.Fact(future, "unobserved"))
        with self.assertRaises(ValueError):
            decision.Fact(complete, "")

    def test_paired_upper_is_not_a_reward(self):
        met = decide(decision.Fact(complete, "mounted"))[0]
        lost = decide(decision.Fact(future, "enemies"), down)[0]
        gap = decide(decision.Fact(future, "unknown", gap="no entry"))[0]
        m = decision.group([decision.contrast(met, gap), decision.contrast(lost, gap)])
        self.assertEqual(
            (m["low"], m["high"], m["referenceRoom"]), (-F(35, 2), F(35, 2), 35)
        )
        self.assertTrue(m["crossesZero"])
        self.assertFalse(m["settled"])
        self.assertEqual(decision.contrast(gap, lost)["participantRoom"], 35)


class Support(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.series = report.archive.restore(report.PUBLIC)
        cls.spec = json.loads((report.PUBLIC / "inputs.json").read_bytes())
        cls.first = report.prepare(cls.spec, cls.series)["square"]

    def sample(self, order="standard", seed=12104004):
        return deepcopy(self.first[("earned", "replication", seed, order, False)])

    def test_replay(self):
        expected = report.render(self.spec, self.series)
        self.assertEqual(set(expected), {p.name for p in report.PUBLIC.iterdir()})
        for name, value in expected.items():
            self.assertTrue(value == (report.PUBLIC / name).read_bytes(), name)
        meta = json.loads(expected["summary.json"])
        self.assertEqual(
            (meta["observations"], meta["contrasts"], meta["seeds"]), (7168, 5120, 256)
        )
        self.assertEqual(meta["grid"], {"primary": "square", "quarantined": {}})
        self.assertEqual(meta["statuses"].keys(), set(decision.Outcome))
        self.assertFalse(meta["rankEligible"])

    def test_missing_is_not_failure(self):
        q, r = self.first["earned", "replication", 12104004, "stay", True]
        raw = audit.inspect("square", True, q, r)
        award, reason = report.score.assess(r, raw)
        self.assertEqual(
            (raw[0].attempt, award.attempt, reason["disposition"]),
            ((65, 65), (65, 100), "missing"),
        )
        self.assertEqual((reason["piratesLow"], reason["piratesHigh"]), (0, 100))
        q, r = self.sample("stay", 12104007)
        raw = audit.inspect("square", False, q, r)
        self.assertEqual(report.score.assess(r, raw)[1]["disposition"], "withdrew")
        r["road"].pop()
        with self.assertRaises(ValueError):
            report.score.assess(r, raw)

    def test_ignore_unseen_future_and_reprice_travel(self):
        for change in (
            "eyes",
            "rank",
            "paid",
            "position",
            "delivery",
            "roll",
            "traveller",
        ):
            with self.subTest(change=change), self.assertRaises(
                grid.RangeConflict if change == "position" else ValueError
            ):
                q, r = self.sample()
                first = r["backup"]["watchLog"][0]
                if change == "eyes":
                    first["index"] += 1
                if change == "rank":
                    r["relief"]["ledger"][0]["inputs"]["slots"] += 1
                if change == "paid":
                    r["paid"].pop()
                if change == "position":
                    first["feet"] += 5
                if change == "delivery":
                    r["vane"] = True
                if change == "roll":
                    r["battle"]["combat"]["order"][0]["face"] += 1
                if change == "traveller":
                    r["backup"]["gone"] = []
                audit.inspect("square", False, q, r)

    def test_waiting_for_own_turn(self):
        for order in ("standard", "overdue", "cover"):
            q, r = self.sample(order)
            audit.inspect("square", False, q, r)
            mission = r["relief"]["mission"]
            self.assertEqual(
                mission["decided"] - r["backup"]["activated"],
                30 if order == "overdue" else 18,
            )
            mission["decided"] -= 6
            with self.assertRaises(ValueError):
                audit.inspect("square", False, q, r)
        _, r = self.sample("standard", 12104007)
        self.assertIsNotNone(r["backup"]["signal"])
        self.assertIsNone(r["relief"]["mission"])

    def test_no_rescue_credit_without_passenger(self):
        _, r = self.sample("standard", 12104020)
        _, base = self.sample("stay", 12104020)
        record = pairs.changes(r, base)
        self.assertEqual(record["extraPassengers"], 1)
        self.assertEqual(pairs.changes(r, r)["extraPassengers"], 0)
        self.assertEqual(pairs.changes(r, r)["alreadyBack"], 1)
        q, r = self.sample("standard", 12104020)
        next(x for x in r["relief"]["ledger"] if x["key"] == "accept")["who"] = "cleric"
        with self.assertRaises(ValueError):
            audit.inspect("square", False, q, r)

    def test_source_controls(self):
        metadata = deepcopy(self.spec)
        metadata["groups"][0][1]["contest_actions.mjs"] = "0" * 64
        with self.assertRaises(ValueError):
            report.prepare(metadata, self.series)
        series = dict(self.series)
        del series["alternating-1"]
        with self.assertRaises(ValueError):
            report.prepare(self.spec, series)

    def test_uncertainty_does_not_reward_incomplete_replacement(self):
        with (report.PUBLIC / "net.csv").open(encoding="utf-8-sig") as src:
            for row in csv.DictReader(src):
                self.assertEqual(
                    F(row["high"]) - F(row["low"]),
                    F(row["participantRoom"]) + F(row["referenceRoom"]),
                )
                if row["brief"] == "earned":
                    self.assertEqual(F(row["routeLow"]) - F(row["low"]), 35)
