"""Chained authority, clock, resources and the first still unresolved decision."""

import csv
import unittest
from copy import deepcopy

from strength.adventure import grid_policy as grid
from strength.adventure import hall_recheck
from strength.adventure import joined_audit as audit
from strength.adventure import joined_limits as limits
from strength.adventure import joined_report as report
from strength.adventure import joined_tail_report as tail


def read(folder, name):
    with (folder / name).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def sample(seed, variant, mode="square", ref=False):
    return (
        lambda q: q["seed"] == seed
        and q["variant"] == variant
        and q["mode"] == mode
        and q["control"] == ref
    )


def events(r, name):
    return [e for e in r["events"] if e["kind"] == name]


class Records(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        examples = [
            sample(68492702, "stride"),
            sample(68492702, "follow"),
            sample(71606323, "swift", "alternating"),
            sample(69204103, "wait", "alternating"),
            sample(68492701, "layered"),
            sample(68492701, "layered", ref=True),
        ]
        batch = report.store.restore(
            report.PUBLIC, lambda q: any(f(q) for f in examples)
        )[1]
        cls.records = [None] * len(examples)
        for x in batch:
            i = next(i for i, f in enumerate(examples) if f(x["input"]))
            cls.records[i] = {**x["observation"], "request": x["input"]}

    def test_full_panel_and_four_rooms_controls(self):
        meta = report.verify()
        self.assertEqual(meta["runs"], 9472)
        self.assertEqual(meta["grid"], {"primary": "square", "quarantined": {}})
        self.assertFalse(meta["rankEligible"])
        old = hall_recheck.verify()
        self.assertEqual((old["runs"], old["corrected"]), (3840, 56))
        self.assertEqual(old["grid"], meta["grid"])

    def test_no_early_damage_during_pursuit(self):
        rows = read(report.PUBLIC, "cases.csv")
        for r in rows:
            if r["reached"] == "1" and r["variant"] not in ("wait", "early", "retreat"):
                self.assertEqual(int(r["dragonAt"]), 111)
        x = deepcopy(self.records[1])
        events(x, "first-arrival")[0]["hp"] = 7
        with self.assertRaisesRegex(ValueError, "entry HP"):
            audit.inspect("square", (), x)
        x = deepcopy(self.records[1])
        events(x, "first-arrival")[0]["team"][0][-1][0] += 1
        with self.assertRaisesRegex(ValueError, "reset"):
            audit.inspect("square", (), x)

    def test_earned_stop_is_not_a_deadline(self):
        x = deepcopy(self.records[0])
        self.assertTrue(
            events(x, "blink") and events(x, "advance-dragon") and x["delivered"]
        )
        self.assertEqual(events(x, "crystal-gift")[0]["at"], 90)
        audit.inspect("square", (), x)
        events(x, "advance-dragon")[0]["moves"][0]["left"] += 5
        with self.assertRaises(grid.RangeConflict):
            audit.inspect("square", (), x)

    def test_only_involuntary_overlap_after_incapacitation(self):
        for r in self.records[2:4]:
            audit.inspect("alternating", (), r)
            x = deepcopy(r)
            x["events"] = [e for e in x["events"] if e["kind"] != "after-reaction"]
            with self.assertRaisesRegex(grid.RangeConflict, "overlap"):
                audit.inspect("alternating", (), x)

    def test_no_free_preparation(self):
        for n in (4, 5):
            r = deepcopy(self.records[n])
            self.assertEqual(len(r["prelude"]["casts"]), 2 if n == 4 else 0)
            self.assertEqual(audit.prelude(r["request"], r), 18)
            r["begin"]["team"][0][7][0] += 1
            with self.assertRaisesRegex(ValueError, "reset"):
                audit.prelude(r["request"], r)
        x = deepcopy(self.records[4])
        x["prelude"]["aid"]["patients"][0][0] = "Wizard"
        with self.assertRaisesRegex(ValueError, "patient"):
            audit.prelude(x["request"], x)

    def test_extended_recovery_and_declined_life(self):
        m = tail.verify()
        self.assertEqual((m["runs"], m["continued"]), (60, 21))
        self.assertEqual(m["grid"], {"primary": "square", "quarantined": {}})
        results = {
            (int(r["seed"]), r["duration"], r["willing"]): r
            for r in read(tail.PUBLIC, "cases.csv")
            if r["grid"] == "square"
        }
        self.assertEqual(results[73308105, "14460", "1"]["recipient"], "Warlock")
        self.assertEqual(results[73308105, "3600", "1"]["actual"], "0")
        for k in ("0", "1"):
            r = results[71606325, "14460", k]
            self.assertEqual(r["costDI"], "1")
            self.assertEqual(int(r["conditional"]), 100 if k == "1" else 45)
        self.assertEqual(results[68492725, "14460", "1"]["outcome"], "no-authority")

    def test_limit_does_not_close_an_active_team(self):
        self.assertFalse(limits.verify()["adopted"])
        closed = {
            "active": 0,
            "unsettled": False,
            "threat": True,
            "independent": False,
            "delayed": False,
        }
        self.assertTrue(limits.may_close(**closed))
        for name, change in {
            "active": 1,
            "unsettled": True,
            "threat": False,
            "independent": True,
            "delayed": True,
        }.items():
            self.assertFalse(limits.may_close(**{**closed, name: change}))
        with self.assertRaises(ValueError):
            limits.may_close(**{**closed, "active": None})
        coast = read(limits.PUBLIC, "outside.csv")
        for mode in grid.MODES:
            row = next(r for r in coast if r["grid"] == mode and r["plan"] == "recover")
            self.assertEqual(
                (row["local"], row["activeOutside"], row["noActive"]), ("92", "89", "3")
            )
