"""An explicit same-episode offer can outlast a fall, but not death."""

import csv
import json
import unittest
from copy import deepcopy
from fractions import Fraction as F

from strength.adventure import shore_check as audit
from strength.adventure import shore_odds as odds
from strength.adventure import shore_report as report
from strength.adventure.grid_policy import RangeConflict


class Care(unittest.TestCase):
    def test_stable_dead_and_awake(self):
        self.assertEqual(
            audit.after_save([0, False, False, 2, 2], 20), [1, False, False, 0, 0]
        )
        self.assertTrue(audit.after_save([0, False, False, 1, 0], 1)[1])
        self.assertTrue(audit.after_save([0, False, False, 0, 2], 10)[2])
        for state in (
            [1, False, False, 0, 0],
            [0, True, False, 3, 0],
            [0, False, True, 0, 0],
        ):
            with self.assertRaises(ValueError):
                audit.after_save(state, 10)

    def test_odds_respect_current_turn(self):
        v = {
            "id": "rogue",
            "initial": [0, False, False, 2, 2],
            "order": [{"id": k} for k in ("wizard", "rogue", "cleric")],
        }
        self.assertEqual(odds.chance(v), F(11, 20))
        v["order"].reverse()
        self.assertEqual(odds.chance(v), F(3, 5) + F(2, 5) * F(11, 20))
        self.assertEqual(odds.chance(v, helpers=1), F(3, 5) + F(2, 5) * F(11, 20))


class Continuity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.series = report.archive.restore(report.PUBLIC)
        cls.meta = json.loads((report.PUBLIC / "inputs.json").read_bytes())
        cls.first = report.match(cls.meta, cls.series)["square"]

    def sample(self, seed=12104072, order="first"):
        return deepcopy(self.first["replication", seed, order])

    def test_public_record(self):
        data = report.render(self.meta, self.series)
        self.assertEqual({f.name for f in report.PUBLIC.iterdir()}, set(data))
        for name, b in data.items():
            self.assertTrue(b == (report.PUBLIC / name).read_bytes(), name)
        result = json.loads(data["summary.json"])
        self.assertFalse(result["rankEligible"])
        self.assertEqual(result["grid"], {"primary": "square", "quarantined": {}})
        self.assertEqual(result["records"], 1280)
        with (report.PUBLIC / "groups.csv").open(encoding="utf-8-sig") as f:
            groups = list(csv.DictReader(f))
        self.assertEqual(len(groups), 20)
        for r in groups:
            if r["block"] != "all":
                continue
            self.assertEqual(int(r["n"]), 320)
            self.assertEqual(
                tuple(
                    int(r[k])
                    for k in ("down", "deadAfter", "delivered", "dead", "wizardDead")
                ),
                (
                    (91, 2, 33, 254, 69)
                    if r["priority"] == "first"
                    else (85, 2, 37, 258, 69)
                ),
            )

    def test_first_gesture_is_bound(self):
        q, r, before = self.sample()
        audit.check("square", q, r, before)
        receipt = r["shore"]["trip"]
        self.assertEqual(receipt["id"], "rogue")
        self.assertEqual(receipt["at"], 40196)
        self.assertEqual(before["relief"]["mission"]["returned"], 40202)
        self.assertIsNone(before["vane"])
        self.assertTrue(r["vane"])
        self.assertEqual(receipt["final"], [0, False, True, 0, 0])
        self.assertEqual(
            [t["kind"] for t in r["shore"]["rescue"]],
            ["medicine", "handoff", "handoff"],
        )
        for key, value in (
            ("to", "elsewhere"),
            ("who", "warlock"),
            ("caster", "cleric"),
            ("episode", 0),
            ("at", 1),
        ):
            v = deepcopy(r)
            v["shore"]["permits"][0][key] = value
            v["shore"]["trip"]["permit"][key] = value
            with self.assertRaises(ValueError):
                audit.check("square", q, v, before)

    def test_no_invented_aid_or_item(self):
        for name in (
            "who",
            "reach",
            "initiative",
            "cost",
            "die",
            "custody",
            "alive",
            "noGrant",
        ):
            q, r, before = self.sample()
            x = r["shore"]
            trip = x["trip"]
            if name == "who":
                x["rescue"][0]["by"] = "wizard"
            elif name == "reach":
                trip["point"][1] += 5
            elif name == "initiative":
                trip["order"].reverse()
            elif name == "cost":
                r["paid"].pop()
            elif name == "die":
                x["rescue"][0]["check"] -= 1
            elif name == "custody":
                x["rescue"].pop()
            elif name == "alive":
                trip["initial"][1] = True
            elif name == "noGrant":
                x["permits"].clear()
            with self.subTest(name=name), self.assertRaises(
                RangeConflict if name == "reach" else ValueError
            ):
                audit.check("square", q, r, before)

    def test_traveller_priority(self):
        a = self.sample(12104038)[1]
        b = self.sample(12104038, "awake")[1]
        self.assertEqual(a["gestures"], b["gestures"])
        self.assertEqual(a["shore"]["trip"]["id"], "warlock")
        self.assertEqual(b["relief"]["mission"]["passengers"], ["wizard", "rogue"])
        self.assertIsNone(a["vane"])
        self.assertTrue(b["vane"])

    def test_time_does_not_select_a_die(self):
        with (report.PUBLIC / "care.csv").open(encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        by = {}
        for r in rows:
            k = tuple(
                r[key] for key in ("seed", "priority", "patient", "by", "kind", "index")
            )
            by.setdefault(k, {})[r["grid"]] = (int(r["at"]), int(r["die"]))
        compared = [v for k, v in by.items() if len(v) == 2 and k[4] == "medicine"]
        self.assertTrue(compared)
        self.assertTrue(any(v["square"][0] != v["alternating"][0] for v in compared))
        self.assertTrue(all(v["square"][1] == v["alternating"][1] for v in compared))
