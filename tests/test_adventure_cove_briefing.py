"""Integration check. Same short rest and observation, different legal holders."""

import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from strength.adventure import cove_briefing as cove


class CoveBriefing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            cls.actual = cove.physical(Path(tmp), (7,))
        cls.observed = {q["plan"]: q for q in cls.actual["receipts"] if q["pick"] == "Wizard:7:0:0:0:0"}

    def test_paired_short_rest_effective_only_on_time(self):
        cases = self.observed
        self.assertEqual(len(cases), 11)
        for arm in ("noBook", "silent", "late", "cutShort"):
            self.assertFalse(cases[arm]["entry"])
            self.assertFalse(cases[arm]["dropped"])
            self.assertEqual(cases[arm]["initial"], cases[arm]["final"])
        self.assertEqual(cases["early"]["opened"], ["B5", "B6"])
        self.assertEqual(cases["early"]["dropped"], "Invisibility")
        self.assertEqual(cases["otherDrop"]["dropped"], "Dimension Door")
        self.assertEqual(cases["late"]["reports"][0]["observed"], 3642)
        self.assertTrue(cases["precaution"]["entry"])
        self.assertFalse(cases["precaution"]["reports"])

    def test_cost_and_noise_for_each_door(self):
        a = self.observed["early"]
        b = self.observed["holdSlot"]
        self.assertEqual(a["initial"][1] - a["final"][1], 2)
        self.assertEqual(len(a["heard"]), 2)
        self.assertEqual(b["initial"][1] - b["final"][1], 1)
        self.assertEqual((b["place"], b["entry"]), ("inner", False))
        for change in [dict(dropped=None), dict(heard=[]), dict(final=a["initial"]), dict(finish=3690)]:
            with self.assertRaises(ValueError):
                cove.validate({**a, **change})

    def test_operator_eligible_instead_of_twice_charging(self):
        self.assertEqual(len(self.actual["receipts"]), 44)
        self.assertEqual(self.actual["skills"][7]["floor"] + self.actual["skills"][7]["mod"], 20)
        for arm in ("toolsKnown", "toolsLate", "toolsPrepared"):
            r = self.observed[arm]
            self.assertEqual((r["lead"], r["entry"]), ("scout", True))
            self.assertEqual(len(r["rolls"]), 2)
            self.assertTrue(all(x["total"] >= 20 for x in r["rolls"]))
            self.assertEqual(r["initial"], r["final"])
            self.assertEqual(r["casts"], [])
            self.assertEqual(r["heard"], [])
        self.assertEqual(self.observed["toolsPrepared"]["dropped"], "Invisibility")
        self.assertIsNone(self.observed["toolsKnown"]["dropped"])
        bad = deepcopy(self.observed["toolsLate"])
        bad["rolls"].pop()
        with self.assertRaises(ValueError):
            cove.validate(bad)
