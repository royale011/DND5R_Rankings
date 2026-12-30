import csv
import unittest
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory

from strength.adventure import chain_windows as day
from strength.storage import ROOT

DATA = ROOT / "docs/work-notes/chain-windows-20261218"


class Windows(unittest.TestCase):
    def test_alternate_order_and_advancement(self):
        pool = day.bank.candidates()
        first = day.plan(pool, 3, first="militia")
        alt = day.plan(pool, 3, first="censer")
        self.assertEqual(first.allocation(), alt.allocation())
        for order, plan, next_day in [("militia", first, "censer"), ("censer", alt, "militia")]:
            (row,) = [x for x in plan.cases if x.key == "pyarados"]
            self.assertEqual((row.chain, row.level, row.status), ("pyarados-" + order, 13, "candidate"))
            self.assertEqual((day.mission(13, order), day.mission(14, order)), (order, next_day))
            with self.assertRaises(ValueError):
                plan.scenario({k: 70 for k in plan.allocation()}, diagnostic=True)
        self.assertFalse(day.completed("militia", nor=True, others=0, secured=True))
        self.assertFalse(day.completed("militia", nor=False, others=5))
        self.assertTrue(day.completed("militia", nor=True, others=1))
        self.assertTrue(day.completed("censer", secured=True))
        with self.assertRaises(ValueError):
            day.mission(15, "censer")

    def test_same_loan_for_all_four_requires_activation(self):
        issued = (True,) * 4
        self.assertEqual(day.gear(issued, issued)["trenchMinutes"], 150)
        inactive = (True, True, False, True)
        self.assertEqual(day.gear(issued, inactive)["trenchMinutes"], 600)
        self.assertEqual(day.gear(issued, inactive)["missingBreathing"], 1)
        with self.assertRaises(ValueError):
            day.gear(inactive, issued)

    def test_story_and_roll_share_one_outcome(self):
        self.assertEqual(day.copy_note(True, False), dict(hasPage=True, dismissed=True))
        self.assertFalse(day.copy_note(False, False)["hasPage"])
        self.assertFalse(day.accusation(False, F(1), F(1)))
        self.assertEqual(day.accusation(True, F(1), F(0)), 1)
        self.assertEqual(day.accusation(True, F(9, 20), F(11, 20)), F(301, 400))
        self.assertEqual(day.check(3, 10, 12), 1)
        self.assertEqual(day.check(3, 10, 14), F(1, 2))

    def test_count_only_distinct_proof(self):
        self.assertEqual(day.evidence_count(["papers", "scale", "scale"]), 2)
        self.assertEqual(day.hearing(0, F(1), F(1)), 0)
        self.assertEqual(day.hearing(1, F(1, 4), F(3, 20)), F(3, 80))
        self.assertEqual(day.hearing(2, F(1, 4), F(3, 20)), F(29, 80))
        self.assertEqual(day.hearing(3, F(0), F(0)), 1)
        with self.assertRaises(ValueError):
            day.evidence_count(["unearned"])

    def test_rebuild(self):
        with TemporaryDirectory() as temp:
            root = Path(temp) / "out"
            day.run(root)
            for name in ["speech.csv", "windows.csv", "audit.json"]:
                self.assertEqual((root / name).read_bytes(), (DATA / name).read_bytes())
        with (DATA / "speech.csv").open(encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(
            {
                float(x["probability"])
                for x in rows
                if x["level"] == "7"
                and x["role"] == "Bard"
                and x["scope"] == "team"
                and x["fourth"] == "Ref"
                and x["context"] == "rolled"
            },
            {0.9925},
        )
        self.assertTrue(
            all(float(x["probability"]) == 1 for x in rows if x["level"] == "13" and x["information"] == "3")
        )
        with (DATA / "windows.csv").open(encoding="utf-8-sig") as f:
            choices = list(csv.DictReader(f))
        self.assertEqual(len(choices), 15)
        self.assertTrue(all(x["rankEligible"] == "False" for x in choices))
