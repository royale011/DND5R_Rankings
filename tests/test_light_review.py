import json
from copy import deepcopy
from unittest import TestCase

from strength.adventure import control_cost, light_patrol, time_view
from strength.adventure import light_review as review
from strength.adventure import review_budget as budget
from strength.adventure.captive_report import data


class ReplayChecks(TestCase):
    def test_published_report(self):
        replay = review.check()
        self.assertEqual(replay["events"], 1143343)
        self.assertEqual(replay["controls"], 234)
        self.assertFalse(replay["rankEligible"])
        self.assertEqual(time_view.PUBLIC.read_bytes(), time_view.make(review.DEST))

    def test_event_or_seed_drift_is_not_an_equivalence(self):
        path = review.DEST
        records = json.loads((path / "events.json").read_bytes())
        fast = json.loads((path / "timings.json").read_bytes())["linux16"]["items"]
        archive = json.loads(review.light_witness.ARCHIVE.read_bytes())
        for kind in ("events", "outcome"):
            changed = deepcopy(records)
            changed["thin"]["rows"][0][3][0][kind] = "0" * 64
            with self.assertRaises(ValueError):
                review.light_witness.validate(changed, fast, archive)
        with self.assertRaises(ValueError):
            review.light_witness.validate(records, fast[::-1], archive)
        records["full"]["rows"][1][3][0]["stamp"] = "1" * 64
        with self.assertRaises(ValueError):
            review.light_witness.validate(records, fast, archive)

    def test_only_facts_can_be_frozen(self):
        src = {"places": [{"reach": [0, 1, 2]}]}
        table = light_patrol.frozen(src)
        src["places"][0]["reach"][0] = 8
        self.assertEqual(table["places"][0]["reach"][0], 0)
        self.assertIs(deepcopy(table), table)
        with self.assertRaises(TypeError):
            table["places"][0]["reach"][0] = 77
        with self.assertRaises(ValueError):
            light_patrol.frozen({"x": object()})

    def test_no_cross_turn_damage_leak(self):
        from strength.adventure.station_lines import View

        example = View(
            {
                "centers": [[5, 3, 0], [6, -1, 0]],
                "rows": [
                    {
                        "seen": [1, 1, 1, 1, 0],
                        "area": [1, 10],
                        "range": [5, 10, 15, 20, 25],
                    }
                ],
            },
            0,
        )
        fast = light_patrol.Sight.read(example)
        for mask in range(32):
            self.assertEqual(fast.burst(mask), example.burst(mask))
        point, _ = fast.burst(1)
        point[0] = -9
        self.assertEqual(fast.burst(1)[0][0], 5)
        with self.assertRaises(ValueError):
            fast.burst(32)

    def test_same_masks_must_not_merge_different_clocks(self):
        board = budget.menu()
        plans = budget.plans(board)
        self.assertEqual(len(plans["full"]), 53)
        self.assertEqual(len(plans["distinct"]), 48)
        self.assertEqual(len(plans["breadth"]), 27)
        self.assertEqual(len(plans["support"]), 32)
        self.assertEqual(plans["swap"] ^ plans["support"], {"3A", "festival"})
        self.assertTrue({"4E@17", "4E@18", "4E@19", "4E@20"} <= plans["distinct"])
        for name, p in plans.items():
            summaries = list(budget.inspect(board, p))
            self.assertTrue(all(t["chains"] >= 5 for t in summaries))
            self.assertEqual([r["levels"] for r in summaries], [4, 6, 6, 4])
            if name in ("support", "breadth"):
                self.assertFalse(any(t["lost"] for t in summaries))
        for removal in ("4E@18", "3A"):
            with self.assertRaises(ValueError):
                list(budget.inspect(board, plans["support"] - {removal}))

    def test_one_new_role_and_one_reserve(self):
        b = budget.menu()
        p = budget.plans(b)["full"]
        tbl = budget.budget_table(review.DEST)
        one = budget.single(b, tbl, p, 0.5, "busy")
        self.assertEqual(sum(one[2].values()), 48 * 2 * 2 * 286)
        self.assertNotIn(1, one[0])
        cold = budget.single(b, tbl, p, 0.5, "busy", start=1, reserve=True)
        self.assertGreater(cold[1], 0)
        self.assertEqual(sum(cold[2].values()), 54 * 2 * 2 * 286)
        self.assertEqual(len(budget.decks()), 439)
        self.assertEqual(len(budget.CLASSES), 13)

    def test_same_total_within_axis_not_across_axes(self):
        for i, amount in enumerate(control_cost.core.AXIS_W):
            w = control_cost.weights(i, [3])
            self.assertAlmostEqual(sum(w.values()), amount / 2)
            self.assertEqual(w[f"control.{i}.3"], 0)
        with self.assertRaises(ValueError):
            control_cost.weights(1, [0, 1, 2, 3])

    def test_scenarios_are_not_rates_of_play(self):
        rows = data(review.DEST / "estimates.csv")
        self.assertEqual(len(rows), 8 * 3 * 2 * 6)
        self.assertTrue(all(v["rankEligible"] == "False" for v in rows))

        def amount(group, pc, rule="none"):
            return float(
                next(
                    t["days"]
                    for t in rows
                    if t["set"] == group
                    and t["pc"] == pc
                    and t["reuse"] == rule
                    and t["pace"] == "busy"
                    and t["proxy"] == "typical"
                )
            )

        self.assertLess(amount("support", "0.5"), amount("full", "0.5"))
        self.assertLess(amount("full", "0.5"), amount("full", "0"))
        self.assertLess(amount("support", "0.5", "env"), amount("support", "0.5"))
        self.assertGreater(amount("full", "1"), 90)
        self.assertGreater(amount("support", "0.5"), 90)
