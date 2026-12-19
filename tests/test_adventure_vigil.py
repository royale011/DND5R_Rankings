"""Audit every native receipt and independently exercise selected counterexamples."""

import csv
import json
import unittest
from collections import Counter
from copy import deepcopy

from strength.adventure import grid_policy as grid
from strength.adventure import vigil_access as access
from strength.adventure import vigil_audit as audit
from strength.adventure import vigil_ledger as ledger
from strength.adventure import vigil_report as report


def rows(name):
    with (ledger.PUBLIC / (name + ".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


class Vigil(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, series, pool = report.parse(ledger.PUBLIC)
        cls.data = {}
        for name, items in series.items():
            for m, ref, k, t, s, _, before, after in items:
                cls.data[name, m, ref, k, t, s] = pool[before][1], pool[after]

    def test_whole_archive(self):
        status = report.verify()
        self.assertEqual(status["grid"], {"primary": "square", "quarantined": {}})
        self.assertEqual((status["records"], status["distinctSeeds"]), (4381, 41))
        self.assertFalse(status["rankEligible"])
        self.assertEqual(len(self.data), 4381)
        self.assertEqual(access.verify()["probes"], 156)

    def test_held_item_is_not_the_end_of_the_day(self):
        table = rows("net")
        counts = {
            (x["phase"], x["arm"], x["choice"]): tuple(
                int(x[n]) for n in ("cases", "wizard", "substitute", "safeDelta")
            )
            for x in table
            if x["grid"] == "square"
        }
        self.assertEqual(counts["healed", "hand", "pair"], (31, 0, 0, 49))
        self.assertEqual(counts["contrast", "hand", "watch"], (31, 30, 6, 49))
        self.assertEqual(counts["healed", "walk", "pair"], (21, 21, 14, 14))
        self.assertEqual(counts["shared", "walk", "pair"], (21, 21, 6, 30))
        self.assertEqual(counts["contrast", "walk", "suspect"], (21, 0, 0, 36))
        for values in table:
            if values["choice"] == "alone":
                self.assertEqual(
                    (values["installedDelta"], values["safeDelta"]), ("0", "0")
                )

    def test_unobserved_movement_and_repeated_seeds(self):
        masked = rows("masked")
        self.assertEqual((len(masked), len({r["seed"] for r in masked})), (7, 3))
        self.assertEqual(
            Counter(r["seed"] for r in masked if r["missed"] == "installed"),
            {"195733018": 4},
        )
        self.assertFalse(any(r["oracle"] == "installed" for r in masked))
        f, p = deepcopy(
            self.data["notices", "square", None, "hand", "secure", 195733018]
        )
        req = {"world": {"situation": {"vigil": "secure"}}}
        test = {"first": {"after": f, "prior": {}}, "after": p}
        key = ("notices", None, "hand", "secure", 195733018)
        self.assertTrue(audit.knowledge("square", key, req, test))
        p["defender"]["plan"]["goal"] = p["defender"]["truth"]
        with self.assertRaisesRegex(ValueError, "hidden"):
            audit.knowledge("square", key, req, test)

    def test_signal_not_a_free_pickup_or_a_free_turn(self):
        check = [
            x
            for x in rows("quick")
            if x["grid"] == "square" and x["arm"] == "hand" and x["first"] == "1"
        ]
        self.assertEqual(len(check), 12)
        self.assertEqual(sum(int(x["pickedUp"]) for x in check), 12)
        self.assertEqual(sum(int(x["shields"]) for x in check), 7)
        self.assertEqual(
            [x["seed"] for x in check if x["stored"] == "installed"], ["208911026"]
        )
        self.assertEqual(sum(int(x["storedDead"]) for x in check), 7)
        f, p = deepcopy(self.data["hands", "square", None, "hand", "secure", 195733004])
        key = ("hands", None, "hand", "secure", 195733004)
        self.assertTrue(audit.order("square", key, f, p))
        p["defender"]["turns"].append({"at": f["end"]["at"]})
        with self.assertRaisesRegex(ValueError, "defender turn"):
            audit.order("square", key, f, p)
        f["actions"][0][3] = "main"
        with self.assertRaisesRegex(ValueError, "unpaid preparation"):
            ledger.remove_stow(f)

    def test_custody_cost_and_missing_installation(self):
        before, after = deepcopy(
            self.data["main", "square", None, "walk", "secure", 195733004]
        )
        actions = audit.pay(before, after)
        audit.result(before, after, actions)
        bad = deepcopy(after)
        bad["debits"].pop()
        with self.assertRaises(ValueError):
            audit.pay(before, bad)
        key = next(k for k, e in actions.items() if e[2] == "install")
        actions.pop(key)
        with self.assertRaisesRegex(ValueError, "journey"):
            audit.result(before, after, actions)

    def test_distance_failure_quarantines_entire_ruler(self):
        bad = {}
        fields = {}
        for mode in grid.MODES:
            f, p = deepcopy(self.data["main", mode, None, "hand", "secure", 195733004])
            fields[mode] = {"one": (f, p), "two": deepcopy((f, p))}
            bad[mode] = p["defender"]["turns"][0]["flight"]

        def reprice(mode, _key, item):
            audit.guard(mode, *item)

        bad["square"]["feet"] += 5
        check = grid.choose(fields, reprice)
        self.assertEqual(check["primary"], "alternating")
        self.assertEqual(list(check["quarantined"]), ["square"])
        bad["alternating"]["feet"] += 5
        with self.assertRaises(grid.RangeConflict):
            grid.choose(fields, reprice)

    def test_absent_spell_or_spent_resistance_must_be_revisited(self):
        data = json.loads((access.PUBLIC / "inputs.json").read_bytes())
        data["items"][0][1]["remaining"] = 0
        with self.assertRaisesRegex(ValueError, "resistance"):
            access.render(data)
