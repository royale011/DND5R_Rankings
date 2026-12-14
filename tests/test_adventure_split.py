"""Returning for a person or a gem must not undo an actual delivery by someone else."""

import csv
import json
import unittest
from collections import Counter
from copy import deepcopy

from strength.adventure import contest_report as old
from strength.adventure import grid_policy
from strength.adventure import split_audit as audit
from strength.adventure import split_boundary as boundary
from strength.adventure import split_report as report
from strength.adventure import split_trials as trials


class Split(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = report.PUBLIC
        cls.data = old.restore(folder)
        index = json.loads((folder / "inputs.json").read_bytes())
        cls.rows = {}
        for g, (mode, control, wait, jobs) in zip(
            index["groups"], trials.batches(), strict=True
        ):
            if control or not wait:
                continue
            for q, r in zip(jobs, cls.data[g["edition"]], strict=True):
                cls.rows[mode, r["relief"]["plan"], r["relief"]["delay"], r["seed"]] = (
                    q,
                    r,
                )

        def read(name):
            with (folder / name).open(encoding="utf-8-sig") as f:
                return list(csv.DictReader(f))

        cls.cases = read("cases.csv")
        cls.screen = read("stable.csv")

    def example(self, seed, plan="fetch", mode="square"):
        return deepcopy(self.rows[mode, plan, 6, seed])

    def test_sealed_rows(self):
        stats = report.verify()
        self.assertEqual(stats["rules"], {"primary": "square", "quarantined": {}})
        self.assertFalse(stats["rankEligible"])
        self.assertEqual(
            (stats["runs"], stats["paired"], stats["conditional"]), (4608, 2304, 216)
        )
        self.assertFalse(set(trials.ORIGINAL) & set(trials.FRESH))
        self.assertTrue(all(r["substitute"] == "False" for r in self.cases))

    def test_local_outcome_without_global_knowledge(self):
        for rule in grid_policy.MODES:
            q, r = self.example(12104009, "aid", rule)
            self.assertTrue(r["gap"] and r["vane"])
            v = audit.validate(r, q)
            audit.inspect(rule, 0, (r, v))
            self.assertEqual(v["couriers"], {"rogue"})
            self.assertEqual(next(t[2] for t in r["slots"] if t[0] == "rogue"), 32)
            score = audit.measure(r)
            self.assertEqual(score["day"]["score"], 100)
            self.assertIsNone(score["pirates"]["score"])
            breath = next(
                e
                for e in r["battle"]["combat"]["tape"]
                if e[0] == 4 and e[2] == "breath"
            )
            self.assertNotIn("rogue", breath[4])
            breath[4].append("rogue")
            with self.assertRaisesRegex(grid_policy.RangeConflict, "off-field"):
                audit.inspect(rule, 0, (r, v))

    def test_both_owners_pay_and_arrive(self):
        for rule in grid_policy.MODES:
            q, r = self.example(12104028, mode=rule)
            p = audit.validate(r, q)
            self.assertEqual(p["couriers"], {"warlock", "rogue"})
            self.assertEqual(
                [j["feet"] for j in p["jumps"]], [360 if rule == "square" else 470] * 2
            )
            self.assertTrue(r["vane"])
            self.assertEqual(len(boundary.external(r)), 4)
            for key in ("mounted", "completed", "departure"):
                forged = deepcopy(r)
                forged["port"]["items"][1][key] = None
                with self.assertRaises(ValueError):
                    audit.validate(forged, q)
            late = deepcopy(r)
            late["rally"]["trips"][0]["departure"] = audit.raid.NIGHT
            with self.assertRaises(ValueError):
                audit.validate(late, q)
            unpaid = deepcopy(r)
            unpaid["paid"] = [x for x in r["paid"] if x[-1] != p["jumps"][0]["id"]]
            with self.assertRaises(ValueError):
                audit.validate(unpaid, q)

    def test_actual_consent_and_information(self):
        q, r = self.example(12104092, "aid")
        proof = audit.validate(r, q)
        self.assertEqual(proof["jumps"][1]["ids"], ["warlock", "wizard"])
        forged = deepcopy(r)
        forged["relief"]["ledger"][0]["inputs"]["bossHealth"] = 0
        with self.assertRaises(ValueError):
            audit.validate(forged, q)
        r["relief"]["ledger"] = [
            x for x in r["relief"]["ledger"] if x["key"] != "accept"
        ]
        with self.assertRaises(ValueError):
            audit.validate(r, q)

    def test_only_checked_alternate_can_replace_all_rows(self):
        packets = {}
        for mode in grid_policy.MODES:
            packets[mode] = {}
            for seed in (12104028, 12104009):
                q, r = self.example(seed, mode=mode)
                packets[mode]["replication", seed] = r, audit.validate(r, q)
        self.assertEqual(
            grid_policy.choose(packets, report.inspect)["primary"], "square"
        )
        packets["square"]["replication", 12104028][1]["jumps"][0]["feet"] += 5
        change = grid_policy.choose(packets, report.inspect)
        self.assertEqual(change["primary"], "alternating")
        self.assertEqual(set(change["quarantined"]), {"square"})
        packets["alternating"]["replication", 12104028][1]["jumps"][0]["feet"] += 5
        with self.assertRaises(grid_policy.RangeConflict):
            grid_policy.choose(packets, report.inspect)

    def test_no_categorical_escape(self):
        for mode in grid_policy.MODES:
            for policy, n, eligible in (("recover", 2, 2), ("clear", 106, 82)):
                data = [
                    r
                    for r in self.screen
                    if r["policy"] == policy and r["rule"] == mode
                ]
                self.assertEqual(len(data), n)
                self.assertEqual(sum(int(r["eligible"]) > 0 for r in data), eligible)
                self.assertTrue(
                    all(
                        int(r["latestWakeIfUndisturbed"]) == int(r["stoppedAt"]) + 14400
                        and r["ifVoiceless"] == "0"
                        for r in data
                    )
                )

    def test_check_whole_cohort_not_just_the_splits(self):
        for rule in grid_policy.MODES:

            def select(label, policy, delay, rule=rule):
                return [
                    r
                    for r in self.cases
                    if r["rule"] == rule
                    and r["watch"] == "True"
                    and r["cohort"] == label
                    and r["policy"] == policy
                    and int(r["waitSeconds"]) == delay
                ]

            base = select("replication", "courier", 6)
            part = [r for r in base if r["splitBefore"] == "True"]
            self.assertEqual(
                Counter(r["cargo"] for r in part), {"0": 37, "1": 40, "2": 11}
            )
            self.assertEqual(sum(r["slots"] == "1" for r in part), 19)
            self.assertEqual(sum(r["before"] == "True" for r in base), 23)
            self.assertEqual(sum(r["restored"] == "True" for r in base), 34)
            for group, policy, lag, n, total in (
                ("replication", "fetch", 6, 128, 42),
                ("replication", "fetch", 18, 128, 43),
                ("fresh", "stay", 6, 64, 21),
                ("fresh", "courier", 6, 64, 22),
                ("fresh", "fetch", 6, 64, 25),
            ):
                rows = select(group, policy, lag)
                self.assertEqual(len(rows), n)
                self.assertEqual(sum(r["restored"] == "True" for r in rows), total)
                self.assertFalse(
                    any(r["before"] == "True" and r["restored"] != "True" for r in rows)
                )


class RecoveryWindow(unittest.TestCase):
    def test_at_most_one_new_door_and_only_with_access(self):
        from strength.adventure.split_rest import after

        basis = [4, 3, 3, 0, 1]
        limit = [4, 3, 3, 3, 2]
        ctx = {"book": True, "used": False, "hp": 1, "uninterrupted": True}
        self.assertEqual(after(basis, limit, **ctx), 2)
        self.assertEqual(after(limit, limit, **ctx), 5)
        for k, v in (
            ("book", False),
            ("hp", 0),
            ("used", True),
            ("uninterrupted", False),
        ):
            self.assertEqual(after(basis, limit, **{**ctx, k: v}), 1)
        self.assertEqual(basis, [4, 3, 3, 0, 1])

    def test_only_the_hypothetical_hour_changes_slots(self):
        from strength.adventure.split_rest import PUBLIC

        with PUBLIC.open(encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 104)
        keys = {(r["rule"], r["cohort"], r["seed"]) for r in rows}
        self.assertEqual(len(keys), len(rows))
        with (report.PUBLIC / "cases.csv").open(encoding="utf-8-sig") as f:
            eligible = {
                (r["rule"], r["cohort"], r["seed"]): r
                for r in csv.DictReader(f)
                if r["watch"] == "True"
                and r["policy"] == "courier"
                and r["splitBefore"] == "True"
                and r["caster"] == "wizard"
            }
        self.assertEqual(keys, set(eligible))
        for r in rows:
            first = eligible[r["rule"], r["cohort"], r["seed"]]
            self.assertEqual((r["firstAt"], r["now"]), (first["first"], first["slots"]))
            self.assertEqual(
                [
                    r[k]
                    for k in (
                        "book",
                        "recoveryUnused",
                        "liveRestOffered",
                        "previousShortRests",
                    )
                ],
                ["True", "True", "False", "1"],
            )
            self.assertEqual(r["now"], r["ifInterrupted"])
            self.assertEqual(int(r["now"]) + 1, int(r["ifFullHour"]))
            self.assertEqual(
                int(r["earliestFinishFromCheck"]), int(r["checkedAt"]) + 3600
            )
            self.assertLess(int(r["earliestFinishFromCheck"]), audit.raid.NIGHT)
        for mode in grid_policy.MODES:
            self.assertEqual(
                Counter(
                    r["cohort"] for r in rows if r["rule"] == mode and r["now"] == "1"
                ),
                {"replication": 19, "fresh": 4},
            )
