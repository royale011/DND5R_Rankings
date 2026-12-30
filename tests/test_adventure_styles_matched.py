import unittest
from dataclasses import replace
from fractions import Fraction as F

from strength import road_overview
from strength.adventure import (
    assignment_entry,
    origin_results,
    same_origin,
    style_report,
)
from strength.adventure import matched_styles as pair
from strength.adventure.captive_report import data


class TestPaired(unittest.TestCase):
    def setUp(self):
        self.history = {"archer": "record-one", "front": "record-two"}

    @staticmethod
    def rows(actor, a, b):
        return [
            pair.Input(
                "roster",
                actor,
                role,
                "square",
                "same",
                8,
                tuple((F(x, 10), F(1, 10)) for x in total),
            )
            for role, total in (("archer", a), ("front", b))
        ]

    def test_wrongly_crossing_the_two_builds(self):
        first = pair.score(self.rows("one", (2, 2), (9, 9)), self.history)
        second = pair.score(self.rows("two", (1, 1), (8, 8)), self.history)
        out = pair.compare(first, second)
        self.assertEqual(out.same, (F(1, 10), F(1, 10)))
        self.assertEqual(out.independent, (F(-3, 5), F(4, 5)))
        self.assertEqual(out.averaged, F(1, 10))
        self.assertFalse(out.switched)
        self.assertIsNone(out.threshold)

    def test_exact_crossover_and_missing_job(self):
        first = pair.score(self.rows("one", (1, 1), (7, 7)), self.history)
        second = pair.score(self.rows("two", (3, 3), (4, 4)), self.history)
        out = pair.compare(first, second)
        self.assertEqual(out.threshold, F(2, 5))
        self.assertEqual(out.averaged, F(1, 20))
        self.assertTrue(out.switched)
        x = self.rows("zero", (7, 7), (1, 1))
        with self.assertRaises(ValueError):
            pair.score([x[0], replace(x[1], data=x[1].data[:1])], self.history)
        with self.assertRaises(ValueError):
            pair.score(x[:1], self.history)
        with self.assertRaises(ValueError):
            pair.score(x, {"archer": "record", "front": "record"})

    def test_copying_rows_and_picking_the_best_each_time(self):
        rows = self.rows("one", (8, 1), (1, 8))
        a = pair.score(rows, self.history)
        self.assertEqual(a, pair.score([rows[0], *rows, rows[0]], self.history))
        self.assertEqual(a.rate.point, F(7, 20))
        self.assertEqual(a.rate.high, a.rate.low)
        self.assertEqual(pair.alternatives(a), F(7, 20))
        with self.assertRaises(ValueError):
            pair.score(rows + [replace(rows[0], data=rows[1].data)], self.history)
        with self.assertRaises(ValueError):
            pair.compare(a, pair.score(rows, self.history, F(3, 4)))

    def test_mixed_panels_or_reserves_are_rejected(self):
        a = self.rows("one", (2, 3), (4, 5))
        base = pair.score(a, self.history)
        for key, value in (
            ("grid", "alternating"),
            ("opening", "different"),
            ("exit", "fast"),
            ("repeat", 4),
        ):
            changed = [replace(t, **{key: value}) for t in a]
            with self.assertRaises(ValueError):
                pair.compare(base, pair.score(changed, self.history))
            with self.assertRaises(ValueError):
                pair.score([a[0], changed[1]], self.history)
        changed = [replace(t, data=tuple((p, F(0)) for p, _ in t.data)) for t in a]
        with self.assertRaises(ValueError):
            pair.compare(base, pair.score(changed, self.history))
        with self.assertRaises(ValueError):
            pair.score([a[0], changed[1]], self.history)
        with self.assertRaises(ValueError):
            pair.score([a[0], replace(a[1], identity="other")], self.history)

    def test_all_fresh_cases(self):
        summary = style_report.verify()
        self.assertEqual(
            sum(summary[k + ".csv"] for k in ("styles", "outcomes", "pairs")), 1476
        )
        rows = data(style_report.PUBLIC / "entries.csv")
        self.assertEqual(
            [int(x["pairs"]) for x in rows], [115544, 19448, 4576, 3432, 14872]
        )
        self.assertEqual(sum(int(x["teleported"]) for x in rows[:-1]), 0)
        examples = data(style_report.PUBLIC / "teleport.csv")
        self.assertEqual(len(examples), int(rows[-1]["teleported"]))
        self.assertTrue(
            any(
                x["seed"] == "3620830050"
                and x["style"] == "front"
                and x["name"] == "neko"
                and x["grid"] == "alternating"
                and (x["arrivedSame"], x["arrivedFast"]) == ("0", "1")
                and (x["deliveredSame"], x["deliveredFast"]) == ("0", "1")
                for x in examples
            )
        )

    def test_same_origin_preserves_front_and_reserve(self):
        self.assertEqual(same_origin.progression()[-1], [12, [10, 20, 18, 8, 17, 8]])
        self.assertEqual(origin_results.verify(), 1656)
        tables = road_overview.payload()
        for tag in ("roleSlice", "originSlice"):
            panel = tables[tag]["square"]["all"]["same"]
            for who, (_, front) in panel["counts"].items():
                self.assertEqual(
                    front,
                    tables["roleSlice"]["square"]["all"]["same"]["counts"][who][1],
                )
            self.assertEqual(
                panel["counts"]["viking"][0], panel["counts"]["fighter"][0]
            )
        for folder, span in ((style_report.PUBLIC, 14), (origin_results.PUBLIC, 7)):
            selected = [
                row
                for row in data(folder / "pairs.csv")
                if row["batch"] == "all"
                and row["repeat"] == "8"
                and row["grid"] == "square"
                and row["exit"] == "same"
            ]
            self.assertEqual(len(selected), 15)
            self.assertEqual(sum(int(v["matchedFlip"]) for v in selected), 2)
            self.assertEqual(sum(int(v["unmatchedFlip"]) for v in selected), span)
            self.assertTrue(
                all(F(v["broadLow"]) < 0 < F(v["broadHigh"]) for v in selected)
            )

    def test_pre_choice_binding_not_exit_outcome(self):
        outcomes = [{"engine": 1, "arrived": 0}, {"engine": 1, "arrived": 1}]
        proof = [["same", "a" * 64, 1], ["fast", "a" * 64, 1]]
        assignment_entry.check(proof, outcomes)
        with self.assertRaises(ValueError):
            assignment_entry.check(proof, [{"engine": 0}, outcomes[1]])
        with self.assertRaises(ValueError):
            assignment_entry.check([proof[0], ["fast", "b" * 64, 1]], outcomes)
        with self.assertRaises(ValueError):
            assignment_entry.check(proof[::-1], outcomes)
