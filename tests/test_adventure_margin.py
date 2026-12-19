import csv
import unittest
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory

from strength.adventure import margin_report as report
from strength.adventure import margin_review as model
from strength.adventure import margin_sources


class Margins(unittest.TestCase):
    def test_exact_opposites_and_only_the_replacement_moves(self):
        old = {10: (100, 100, 40, 40), 11: (200, 200, 200, 200)}
        new = {10: (120, 120, 120, 120), 11: (200, 200, 200, 200)}
        d = model.compare(old, new)
        self.assertEqual(
            (d["direction"], d["teamChangeLow"], d["refChangeLow"], d["netChangeLow"]),
            ("opposite-up", "5", "20", "-15"),
        )
        rev = model.compare(new, old)
        self.assertEqual(
            (rev["direction"], rev["netChangeLow"]), ("opposite-down", "15")
        )
        self.assertEqual(model.classify((0, 0), (-4, -4)), "ref-only-up")
        self.assertEqual(model.classify((4, 4), (4, 4)), "flat-gap")
        self.assertEqual(model.classify((3, 3), (-1, 1)), "aligned")
        self.assertEqual(model.classify((0, 1), (3, 4)), "open")
        self.assertEqual(model.classify((2, 4), (3, 7)), "open")
        self.assertEqual(model.classify((1, 2), (3, 7)), "opposite-up")

    def test_no_mixed_openings_or_role_swap(self):
        a = model.Cells()
        ctx = model.Context("4D", "Cleric", "actual", "straight", "1", "near")
        args = (ctx, (("action", "direct"),), 1, model.mask("Y--"), model.mask("--Y"))
        with self.assertRaises(ValueError):
            a.add(*args)
        a.add(*args, ("Y--", "--Y"))
        with self.assertRaises(ValueError):
            a.add(*args, ("Y--", "--Y"))
        with self.assertRaises(ValueError):
            model.compare({1: (0, 0, 0, 0)}, {2: (0, 0, 0, 0)})
        with self.assertRaises(ValueError):
            model.mask("YY")
        with self.assertRaises(ValueError):
            model.read("71.01")
        with self.assertRaises(ValueError):
            model.read("15", "0")
        with self.assertRaises(ValueError):
            margin_sources.load(
                "retry/workshop",
                [
                    {
                        "control": "False",
                        "cohort": "a",
                        "layout": "near",
                        "policy": "usual",
                        "plan": "mass",
                        "seed": "1",
                        "disabled": "0",
                        "moved": "1",
                        "proof": "0",
                        "mage": "0",
                        "observed": "42.5",
                        "verified": "42.5",
                    }
                ],
            )

    def test_masks_and_tally_do_not_confuse_exit_with_pillar(self):
        ctx = model.Context("4D", "Cleric", "actual", "straight", "1", "near")
        cells = model.Cells()
        for plan, ours, theirs in [("direct", "YYY", "YY-"), ("clock", "YY-", "-Y-")]:
            cells.add(
                ctx,
                (("action", plan),),
                1,
                model.mask(ours),
                model.mask(theirs),
                (ours, theirs),
            )
        (row,) = model.comparisons("example", cells)
        self.assertEqual(row["direction"], "opposite-down")
        self.assertEqual(
            (row["teamBody"], row["refPillar"], row["teamExit"]), (-1, -1, 0)
        )
        self.assertEqual(F(row["netChangeLow"]), F(55, 2))

    def test_no_false_precision_or_forced_aggregation(self):
        self.assertEqual(
            model.compare({4: (0, 100, 30, 70)}, {4: (80, 110, 80, 120)})["direction"],
            "open",
        )
        self.assertEqual(
            model.compare({4: (60, 65, 30, 35)}, {4: (70, 75, 110, 130)})["direction"],
            "opposite-up",
        )
        ctx = model.Context("2D", "Wizard", "vane", "square", "1", "fixed")
        cells = model.Cells()
        for a, b in [("clock", "first"), ("direct", "last")]:
            cells.add(ctx, (("plan", a), ("timing", b)), 1, (100, 100), (200, 200))
        self.assertEqual(list(model.comparisons("example", cells)), [])
        with TemporaryDirectory() as d:
            root = Path(d)
            for k in ("20261213", "20261214"):
                path = root / ("item-" + k)
                path.mkdir()
                (path / "results.csv").write_text("seed")
            with self.assertRaises(ValueError):
                margin_sources.paths(root)

    def test_all_registered_history(self):
        meta = report.run()
        self.assertIs(meta["rankEligible"], False)
        self.assertGreater(meta["paired"]["comparisons"], 15000)
        self.assertIn("coord/pairs", meta["paired"]["scopes"])
        with (report.PUBLIC / "check-opposites.csv").open(encoding="utf-8-sig") as file:
            rows = list(csv.DictReader(file))

        def roster(mode):
            return {
                (r["key"], r["variant"])
                for r in rows
                if r["outcome"] == "carving"
                and r["change"] == mode
                and r["team"] == "half"
            }

        self.assertEqual(len(roster("coordination")), 216)
        self.assertEqual(roster("coordination"), roster("combined"))
        self.assertEqual(roster("coordination"), roster("first-coordination"))
        with (report.PUBLIC / "opposites.csv").open(encoding="utf-8-sig") as file:
            contrasts = list(csv.DictReader(file))
        self.assertTrue({"4A", "4D", "2D"} <= {r["day"] for r in contrasts})
        for r in contrasts:
            self.assertLess(F(r["teamChangeLow"]) * F(r["netChangeLow"]), 0)
            self.assertLess(F(r["teamChangeHigh"]) * F(r["netChangeHigh"]), 0)
            if r["day"] == "4D":
                self.assertEqual(
                    F(r["teamChangeLow"]) - F(r["refChangeHigh"]), F(r["netChangeLow"])
                )
                self.assertEqual(
                    F(r["teamChangeHigh"]) - F(r["refChangeLow"]), F(r["netChangeHigh"])
                )
