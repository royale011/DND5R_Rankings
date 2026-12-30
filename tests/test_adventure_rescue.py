"""Timing is decided before rolls. Reported alternatives never overwrite the actual history."""

import unittest
from copy import deepcopy

from strength.adventure import draw_report as records
from strength.adventure import rescue_audit as audit
from strength.adventure import rescue_report as report


class Rescue(unittest.TestCase):
    def test_every_record_both_enemy_instructions(self):
        for scene in ("guard", "sentence"):
            summary = report.verify(scene)
            self.assertFalse(summary["rankEligible"])
            self.assertEqual(summary["runs"], 5632)
            self.assertEqual(summary["grid"], {"primary": "square", "quarantined": {}})
            self.assertGreater(summary["forks"], 0)

    def test_forks_need_an_identical_paid_prefix(self):
        rows = records.restore(report.folder("guard"), "4A")[2]
        pack = {
            r["input"]["policy"]: r
            for r in rows
            if r["input"]["seed"] == 76001801
            and not r["input"]["control"]
            and r["input"]["mode"] == "square"
        }
        q = pack["regular"]["input"]
        main = pack["regular"]["observation"]
        other = deepcopy(pack["later"]["observation"])
        i = audit.pair(main, other)
        self.assertIsNotNone(i)
        self.assertTrue(main["events"][i]["signs"]["failed"])
        other["events"][i]["before"] = "0" * 64
        self.assertRaises(ValueError, audit.pair, main, other)
        fake = deepcopy(main)
        fake["events"][i]["signs"]["window"] = "first"
        self.assertRaises(ValueError, audit.check_policy, q, fake)
        fake = deepcopy(main)
        fake["events"][i]["signs"]["hidden"] = True
        self.assertRaises(ValueError, audit.check_policy, q, fake)

    def test_reconstruct_camp_and_no_automatic_recovery_of_wish(self):
        result = report.verify("camp")
        self.assertEqual(result["runs"], 3584)
        self.assertEqual(result["grid"]["primary"], "square")
        cohort = records.restore(report.folder("camp"), "4A")[2]
        x = next(
            v
            for v in cohort
            if v["input"]["policy"] == "force"
            and v["observation"]["camp"]["stress"]["lost"]
        )
        q = x["input"]
        r = x["observation"]
        self.assertEqual(r["begin"]["team"][0][7][8], 1)
        self.assertFalse(r["wishPayments"])
        fake = deepcopy(r)
        fake["camp"]["recovery"].pop()
        self.assertRaises(ValueError, audit.camp, q, fake)
        fake = deepcopy(r)
        fake["camp"]["stress"]["lost"] = False
        self.assertRaises(ValueError, audit.camp, q, fake)
        fake = deepcopy(r)
        fake["wishPayments"] = [{}]
        self.assertRaises(ValueError, audit.camp, q, fake)
        fake = deepcopy(r)
        self.assertRaises(
            ValueError,
            audit.camp,
            {**q, "request": {**q["request"], "verified": False}},
            fake,
        )
        y = next(
            x
            for x in cohort
            if x["input"]["policy"] == "ward"
            and x["observation"]["camp"]["ward"]
            and x["observation"]["camp"]["ward"]["used"]
        )
        yy = deepcopy(y["observation"])
        yy["events"].append(next(e for e in yy["events"] if e["kind"] == "ward-spent"))
        self.assertRaises(ValueError, audit.camp, y["input"], yy)
