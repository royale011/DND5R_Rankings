"""Checks independent of rank. Deliberately corrupt a copy, never the archive."""

import csv
import json
import unittest
from collections import Counter
from copy import deepcopy

from strength.adventure import grid_policy as grid
from strength.adventure import perch_audit as audit
from strength.adventure import perch_dice as dice
from strength.adventure import perch_report as report
from strength.adventure import perch_window as window


def read(name):
    with (report.PUBLIC / (name + ".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def sealed(name):
    with (report.PUBLIC / (name + ".jsonl")).open("rb") as f:
        for line in f:
            yield json.loads(line)


class Perch(unittest.TestCase):
    def test_all_prefixes_and_alternate(self):
        meta = report.verify()
        self.assertFalse(meta["rankEligible"])
        self.assertEqual(meta["grid"], {"primary": "square", "quarantined": {}})
        self.assertEqual(meta["effective"], 1552)
        self.assertEqual(
            meta["batches"],
            {
                "base": 598,
                "assisted": 554,
                "down": 44,
                "directions": 356,
                "floor": 33,
                "repeat": 264,
            },
        )
        raw = read("cases")
        self.assertEqual(len(raw), 1552)
        triggered = [x for x in raw if x["order"] == "recover"]
        self.assertEqual(
            Counter(x["start"] for x in triggered),
            {"hand-contact": 292, "guide-contact": 135, "entry-contact": 83},
        )
        self.assertEqual(sum(int(x["offered"]) for x in raw), 33)
        for x in raw:
            self.assertEqual(sum(int(x[k]) for k in ("safe", "dead", "unconfirmed")), 4)
            if x["installed"] == "1":
                self.assertLess(int(x["latestDeparture"]), int(x["night"]))
                self.assertLess(int(x["latestDeparture"]), int(x["installedAt"]))

    def test_different_questions_have_different_controls(self):
        pairs = read("paired")

        def compare(arm, policy, mode="square"):
            return [
                q
                for q in pairs
                if (q["arm"], q["policy"], q["mode"]) == (arm, policy, mode)
            ]

        for arm in ("edge", "back"):
            data = compare(arm, "chart")
            self.assertEqual(len(data), 44)
            self.assertEqual({x["confirmedDelta"] for x in data}, {"0"})
            self.assertEqual(
                sum(x["after"] == "installed" for x in data),
                38 if arm == "edge" else 44,
            )
            self.assertEqual(
                sum(
                    not x["confirmedDelta"]
                    for x in compare(arm, "chart", "alternating")
                ),
                6,
            )
        self.assertEqual(
            Counter(x["confirmedDelta"] for x in compare("edge", "standard")),
            {"-1": 2, "0": 40, "1": 2},
        )
        self.assertEqual({x["safeDelta"] for x in compare("edge", "escape")}, {"0"})
        self.assertTrue(
            all(int(x["deadDelta"]) >= 0 for x in compare("edge", "overdue"))
        )

    def test_failed_attack_reaction_cannot_shift_the_roll(self):
        event = [
            1,
            "warlock",
            "legend",
            "pounce",
            "wizard",
            2,
            '["legend",1,"pounce","wizard"]/1',
        ]
        ward = [1, "warlock", "shield", "wizard", 16, 21]
        hit = [
            1,
            "warlock",
            "attack",
            "Sablewing",
            "wizard",
            "rend",
            [9],
            0,
            20,
            21,
            False,
        ]
        actual = dice.legends([event, ward, hit])
        self.assertEqual(actual[(1, event[-1])], ("warlock", [9]))
        for change in (
            lambda t: t[1].__setitem__(3, "rogue"),
            lambda t: t[1].__setitem__(5, 99),
            lambda t: t[2].__setitem__(4, "rogue"),
        ):
            bad = deepcopy([event, ward, hit])
            change(bad)
            with self.assertRaises(ValueError):
                dice.legends(bad)

    def test_prone_charge_and_recovery(self):
        record = next(
            v
            for v in sealed("base")
            if v[2] == "recover" and v[3] == 195733030 and v[1] == "edge"
        )
        q = {"world": {"situation": {"strategy": "recover", "ledge": [85, 55, 40]}}}
        s = record[5]
        self.assertEqual(s["stage"], "lair")
        trace = s["record"]["combat"]["tape"]
        get = lambda k: next(e for e in trace if e[2] == k and e[1] == "rogue")
        self.assertEqual(get("rise")[4], 15)
        self.assertEqual(
            [(e[5], e[9], e[10]) for e in trace if e[2] == "step" and e[0] == 2],
            [(5, 20, 30), (4, 25, 30), (3, 30, 30)],
        )
        self.assertTrue(
            any(
                "B13-gem" in e[4] and e[3] == "stop/B13-turn>B13-cover/1"
                for e in s["falls"]
            )
        )
        self.assertGreaterEqual(
            len(
                [
                    e
                    for e in trace
                    if e[2] == "death" and e[3] == "warlock" and e[4] == 20
                ]
            ),
            2,
        )
        self.assertEqual(
            q["world"]["situation"]["ledge"],
            next(
                x[-1] for x in s["record"]["combat"]["initial"] if x[0] == "Sablewing"
            ),
        )
        self.assertFalse(s["jumps"])
        self.assertLessEqual(s["record"]["combat"]["round"], 30)

    def test_drop_and_rise_are_not_interchangeable(self):
        for record in sealed("base"):
            if (
                record[1] == "edge"
                and record[2] == "recover"
                and record[3] == 195733020
            ):
                s = record[5]
                break
        else:
            self.fail("missing fall")
        self.assertTrue(any("B13-gem" in e[4] for e in s["falls"]))
        self.assertTrue(any(e[0] == "warlock" and e[2] == "take" for e in s["actions"]))
        self.assertEqual(
            s["end"]["gems"], [["B6-gem", "vane", None], ["B13-gem", "vane", None]]
        )
        audit.paid(s)
        for change in (
            lambda a: a["debits"].pop(0),
            lambda a: a["actions"].append(a["actions"][0]),
        ):
            bad = deepcopy(s)
            change(bad)
            with self.assertRaises(ValueError):
                audit.paid(bad)

    def test_keep_real_custody_and_shore_clocks(self):
        s = next(
            v[5]
            for v in sealed("base")
            if v[:4] == ["square", "edge", "recover", 195733020]
        )
        probe = {
            "prior": {
                "next": {"actions": [[None] * 5 + [0]]},
                "last": {
                    "completed": [
                        ["rogue", None, "offer-passage", None, None, None, "warlock"]
                    ]
                },
                "night": 70000,
            },
            "after": s,
        }
        audit.receipts("square", probe)
        for corrupt in (
            lambda r: r["after"]["falls"].clear(),
            lambda r: r["prior"].update(night=1),
            lambda r: r["after"]["jumps"][0].update(offset=[215, 380, 5]),
            lambda r: r["after"]["actions"].pop(),
            lambda r: r["prior"]["last"].update(completed=[]),
        ):
            x = deepcopy(probe)
            corrupt(x)
            with self.assertRaises(ValueError):
                audit.receipts("square", x)

    def test_empty_handed_return_is_not_a_reset(self):
        meta = window.verify()
        self.assertEqual(meta["runs"], 273)
        self.assertFalse(meta["rankEligible"])
        with (window.PUBLIC / "events.csv").open(encoding="utf-8-sig") as stream:
            items = list(csv.DictReader(stream))
        data = [r for r in items if r["grid"] == "square" and r["arm"] == "hand"]
        self.assertEqual(len(data), 31)
        self.assertTrue(
            all(r["seenHand"] == r["bothReady"] == r["oneFlight"] == "1" for r in data)
        )
        self.assertEqual(sum(int(r["firstWindow"]) for r in data), 12)
        self.assertFalse(any(r["firstWindow"] == r["landing"] == "1" for r in data))

    def test_legendary_pairing_keeps_real_opportunities(self):
        policy = [x for x in read("reactions") if x["plan"] == "standard"]
        self.assertEqual(len(policy), 44)
        self.assertEqual(sum(int(v["changedTurn"]) for v in policy), 21)
        self.assertTrue(any(v["events"] != v["unassisted"] for v in policy))
        self.assertEqual(sum(v["after"] == "installed" for v in policy), 37)

    def test_no_travelling_through_the_bluff(self):
        evidence = {"cells": [[85, 55, 40], [90, 60, 35]]}
        with self.assertRaises(grid.RangeConflict):
            audit.path_ok("Sablewing", evidence)
        audit.path_ok("Sablewing", {"cells": [[85, 55, 40], [90, 60, 40]]})
