"""The trade-off is measured at the table. No risk multiplier or in-sample winner."""

import csv
import unittest
from copy import deepcopy
from fractions import Fraction
from xml.etree import ElementTree

from strength.adventure import draw_report as archive
from strength.adventure import frontier_confirm as check
from strength.adventure import frontier_crown_report as crown
from strength.adventure import frontier_explain as explain
from strength.adventure import frontier_follow_report as follow
from strength.adventure import frontier_position as position
from strength.adventure import frontier_report as report
from strength.adventure import frontier_town_report as town
from strength.adventure import grid_policy as grid
from strength.adventure import pareto


def read(folder, name):
    with (folder / (name + ".csv")).open(encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


class Decisions(unittest.TestCase):
    def test_exact_front_tie_and_resource_veto(self):
        a = pareto.Point(3, 401, 2, 1, (1, 2))
        b = pareto.Point(3, 400, 2, 1, (2, 0))
        c = pareto.Point(3, 401, 3, 0, (2, 2))
        self.assertEqual(a.reading("task"), Fraction(401, 6))
        self.assertEqual(pareto.frontier({"a": a, "tie": a, "b": b})["b"], ("a", "tie"))
        self.assertFalse(pareto.dominates(a, b, True))
        self.assertTrue(pareto.dominates(c, a))
        self.assertFalse(pareto.dominates(c, a, True))
        self.assertFalse(pareto.dominates(a, a, True))
        self.assertRaises(
            ValueError, pareto.dominates, a, pareto.Point(4, 399, 2, 1, (1, 2))
        )
        self.assertRaises(ValueError, pareto.Point, 3, 601, 0, 0)
        self.assertRaises(ValueError, pareto.Point, 3, 600, 3, 1)

    def test_tied_plans_respect_registration_no_substitute(self):
        a = pareto.Point(4, 640, 4, 0)
        b = pareto.Point(4, 680, 3, 0)
        sample = {"ordinary": a, "other": a}
        menu = ["ordinary", "other"]
        self.assertEqual(pareto.select(sample, "safety", 100, menu), "ordinary")
        self.assertEqual(
            pareto.transfer(
                sample, [sample, {"ordinary": b, "other": a}], "safety", 90, menu
            ),
            ("ordinary", "missed"),
        )
        self.assertEqual(
            pareto.transfer(sample, [sample], "task", 85, menu), (None, "missing")
        )
        self.assertRaises(
            ValueError, pareto.transfer, sample, [{"ordinary": a}], "task", 1, menu
        )
        self.assertRaises(ValueError, pareto.select, sample, "task", 101, menu)

    def test_shared_indices_keep_constant_pairs_unestimated(self):
        self.assertEqual(pareto.paired_band((3,) * 128), (None, None))
        self.assertRaises(ValueError, pareto.paired_band, (0, 1, 2))
        lo, hi = pareto.paired_band((1, -1) * 16)
        self.assertLess(lo, 0)
        self.assertGreater(hi, 0)
        self.assertEqual(explain.differences(80, 70, 79, 62), (-1, -8, 10, 17, 7))

    def test_unknown_outcomes_do_not_dominate(self):
        a = {"arrived": (5, 8), "safe": (0, 1)}
        b = {"arrived": (3, 4), "safe": (0, 1)}
        self.assertFalse(town.dominates(a, b))
        self.assertTrue(town.dominates({**a, "safe": (1, 1)}, b))
        self.assertEqual(
            town.contrast(
                dict.fromkeys(town.AXES, (2, 5)), dict.fromkeys(town.AXES, (3, 6)), 2
            )[:2],
            [-2, 1],
        )

    def test_both_modes_reject_a_lost_footprint(self):
        row = [48, "rogue", 30, -60, "axe-3", 197.5, 232.5, 10, 0, 290]
        for mode, expected in zip(grid.MODES, (290, 370), strict=True):
            self.assertEqual(town.approach(mode, row), expected)
            self.assertRaises(
                grid.RangeConflict, town.approach, mode, [*row[:7], 5, *row[8:]]
            )
        invalid = {m: {0: row, 1: [*row[:7], 5, *row[8:]]} for m in grid.MODES}
        check = lambda m, _key, value: town.approach(m, value)
        self.assertRaises(grid.RangeConflict, grid.choose, invalid, check)
        invalid["alternating"][1] = row
        decision = grid.choose(invalid, check)
        self.assertEqual(decision["primary"], "alternating")
        self.assertEqual(set(decision["quarantined"]), {"square"})
        self.assertRaises(
            ValueError,
            grid.choose,
            {"square": {1: row}, "alternating": {2: row}},
            check,
        )

    def test_arriving_unconscious_requires_stability_and_safety(self):
        r = {
            "arriving": [
                [f"civil-{i}", 12, "south-safe", 0, False] for i in range(1, 9)
            ],
            "localVitals": [[f"civil-{i}", i > 1, 0, 0, i == 3] for i in range(1, 9)],
            "alive": [],
            "residentSaves": [],
        }
        self.assertEqual([v[-1] for v in town.census(r)[:3]], ["U", "H", "S"])
        r["alive"] = ["hostile"]
        self.assertEqual(town.census(r)[1][-1], "S")

    def test_old_examples_need_both_changes(self):
        rec = read(crown.PUBLIC, "cases")
        rows = [
            q
            for q in rec
            if q["mode"] == "square"
            and q["seat"] == "Cleric"
            and q["seed"] in ("23679207", "32550407", "32550410")
        ]
        self.assertEqual(len(rows), 12)
        for row in rows:
            self.assertEqual(row["received"] == "1", row["version"] == "both")
            self.assertEqual(row["direct"], row["received"])
        self.assertEqual(
            sorted(int(row["round"]) for row in rows if row["direct"] == "1"),
            [12, 12, 13],
        )

    def test_real_custody_and_a_free_endpoint(self):
        rows = archive.restore(crown.PUBLIC, "4A")[2]
        x = next(
            i
            for i in rows
            if i["input"]["seed"] == 23679207
            and i["input"]["mode"] == "square"
            and not i["input"]["control"]
            and i["input"]["version"] == "both"
        )
        q = x["input"]
        r = deepcopy(x["observation"])
        self.assertTrue(crown.history(q, r)[0])
        r["custody"][1]["holder"] = "Valithria"
        self.assertRaises(ValueError, crown.history, q, r)
        r = deepcopy(x["observation"])
        gift = next(e for e in r["events"] if e["kind"] == "crystal-gift")
        gift["contact"][1]["y"] -= 1
        self.assertRaises(grid.RangeConflict, crown.history, q, r)
        r = deepcopy(x["observation"])
        walk = next(e for e in r["events"] if e["kind"] == "gift-walk")
        walk["steps"] = walk["steps"][:1]
        walk["after"] = walk["left"] - 5
        self.assertRaises(grid.RangeConflict, crown.history, q, r)

    def test_funded_prevention(self):
        rows = archive.restore(town.PUBLIC, "2A")[2]
        x = next(
            x
            for x in rows
            if x["input"]["priority"] == "residents"
            and any(e["action"] == "Aid" for e in x["observation"]["events"])
        )
        q = x["input"]
        r = deepcopy(x["observation"])
        self.assertRaises(ValueError, town.protection, {**q, "control": True}, r)
        self.assertRaises(ValueError, town.protection, {**q, "priority": "without"}, r)
        e = town.protection(q, r)[0]
        e["changes"][0][-1] += 5
        self.assertRaises(ValueError, town.protection, q, r)
        r = deepcopy(x["observation"])
        r["paid"] = []
        self.assertRaises(ValueError, town.protection, q, r)

    def test_wish_cannot_duplicate_mass_heal_or_erase_strain(self):
        rows = archive.restore(follow.PUBLIC, "4A")[2]
        for option in ["copy", "restore"]:
            x = next(
                z
                for z in rows
                if z["input"]["option"] == option and z["observation"]["wishPayments"]
            )
            q = x["input"]
            r = deepcopy(x["observation"])
            follow.cost(q, r)
            r["wishPayments"][0][4] = "Mass Heal"
            self.assertRaises(ValueError, follow.cost, q, r)
            r = deepcopy(x["observation"])
            e = next(
                a
                for a in r["events"]
                if a["kind"] == "wish-attempt" and not a["interrupted"]
            )
            if option == "restore":
                e["strain"]["lost"] = not e["strain"]["lost"]
            else:
                e["changes"][0][-2] = 700
            self.assertRaises(ValueError, follow.cost, q, r)

    def test_reconstruct_even_the_missing_thresholds(self):
        summary = report.verify()
        self.assertFalse(summary["rankEligible"])
        self.assertEqual(
            (
                summary["records"],
                summary["routes"],
                summary["primary"],
                summary["baseline"],
            ),
            (2592, 15552, "respond/regular", 640),
        )
        folder = report.evidence.PUBLIC
        cases = read(folder, "cases")
        self.assertEqual(sum(r["role"] == "control" for r in cases), 192)
        self.assertEqual(sum(r["role"] == "primary" for r in cases), 2560)
        missed = [
            r
            for r in read(folder, "thresholds")
            if r["ClericStatus"] != "met" or r["RefStatus"] != "met"
        ]
        self.assertTrue(missed and all(not r["difference"] for r in missed))
        self.assertEqual(
            ElementTree.parse(folder / "plans.svg").getroot().get("role"), "img"
        )

    def test_wish_validation_never_reuses_a_seed(self):
        known = {q["seed"] for q in check.study.crown.inputs()}
        new = {q["seed"] for q in check.inputs()}
        self.assertEqual(len(new), 128)
        self.assertFalse(known & new)
        result = check.verify()
        self.assertEqual(result["runs"], 2048)
        self.assertFalse(result["rankEligible"])
        self.assertEqual(result["grid"]["primary"], "square")

    def test_movement_is_a_separate_decision(self):
        value = position.verify()
        self.assertFalse(value["rankEligible"])
        self.assertEqual((value["runs"], value["baseline"]), (192, 192))
        points = read(position.PUBLIC, "groups")
        self.assertEqual(len(points), 36)
        self.assertEqual(
            len({(p["grid"], p["block"], p["action"], p["movement"]) for p in points}),
            36,
        )
        for p in points:
            self.assertEqual(
                sum(int(p[key]) for key in ["more", "same", "less"]), int(p["n"])
            )
            if p["action"] == "without":
                self.assertEqual(p["diffInside"], "0")
                self.assertEqual(p["same"], p["n"])

    def test_reconstruct_all_four_grid_series(self):
        for result, n in ((town.verify(), 960), (crown.verify(), 2048)):
            self.assertFalse(result["rankEligible"])
            self.assertEqual(result["runs"], n)
            self.assertEqual(result["grid"], {"primary": "square", "quarantined": {}})
        data = follow.verify()
        self.assertEqual(data["counts"], {"2A": 328, "4A": 768})
        self.assertFalse(data["rankEligible"])
        self.assertTrue(
            all(
                q["primary"] == "square" and not q["quarantined"]
                for q in data["decisions"].values()
            )
        )


if __name__ == "__main__":
    unittest.main()
