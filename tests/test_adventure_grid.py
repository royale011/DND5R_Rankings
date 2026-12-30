"""Recompute public readings, then challenge the measurement and the fallback."""

import copy
import json
import tempfile
import unittest
from pathlib import Path

from strength.adventure import grid_audit as audit
from strength.adventure import grid_outlook as outlook
from strength.adventure import grid_policy as policy
from strength.adventure import grid_report as report


class Rules(unittest.TestCase):
    def test_identity_and_payment(self):
        facts = report.verify()
        self.assertEqual((facts["openings"], facts["plays"]), (840, 1680))
        self.assertFalse(facts["rankEligible"])
        self.assertEqual(facts["rules"], {"primary": "square", "quarantined": {}})

    def test_reroute_only_after_verified_fault(self):
        rows = {
            "square": {"actor": 380, "ref": 380},
            "alternating": {"actor": 485, "ref": 485},
        }

        def check(mode, who, distance):
            policy.consistent(
                distance == audit.span([-215, -380, 0], mode), "wrong range"
            )

        self.assertEqual(policy.choose(rows, check)["primary"], "square")
        rows["square"]["actor"] = 381
        result = policy.choose(rows, check)
        self.assertEqual(result["primary"], "alternating")
        self.assertEqual(result["quarantined"], {"square": [["actor", "wrong range"]]})
        rows["alternating"]["ref"] = 475
        with self.assertRaises(policy.RangeConflict):
            policy.choose(rows, check)
        del rows["alternating"]["ref"]
        with self.assertRaisesRegex(ValueError, "paired"):
            policy.choose(rows, check)

    def test_missing_evidence_stays_missing(self):
        with self.assertRaisesRegex(ValueError, "missing guide"):
            policy.choose(
                {m: {"actor": 1} for m in policy.MODES}, lambda *_: self.missing()
            )

    @staticmethod
    def missing():
        raise ValueError("missing guide")

    def test_grid_handoff(self):
        series = report.archive.restore(report.PUBLIC, {})
        index = json.loads((report.PUBLIC / "inputs.json").read_bytes())
        for spec, (_, _, place, mode, plan) in zip(
            index["groups"], report.trials.plans(), strict=True
        ):
            if place != "original" or mode != "square":
                continue
            for row, q in zip(series[spec["edition"]], plan, strict=True):
                if row["label"] != "position" or not row["route"]["transits"]:
                    continue

                def check(change, row=row, mode=mode, place=place, q=q):
                    other = copy.deepcopy(row)
                    change(other)
                    audit.inspect(mode, None, (place, q, other))

                self.assertIsNone(check(lambda r: None))
                with self.assertRaisesRegex(ValueError, "invented course"):
                    check(lambda r: r["route"]["log"][0]["vector"].__setitem__(0, 71))
                with self.assertRaisesRegex(policy.RangeConflict, "teleport"):
                    check(lambda r: r["grid"]["ranges"].__setitem__(0, 485))
                with self.assertRaisesRegex(policy.RangeConflict, "passed contact"):
                    check(lambda r: r["grid"]["interrupted"].update(step=2))
                with self.assertRaisesRegex(policy.RangeConflict, "charged beyond"):
                    check(lambda r: r["grid"].update(walk=r["grid"]["walk"] + 5))
                return
        self.fail("missing interrupted cast")

    def test_radii(self):
        for place in ("original", "slope", "raised"):
            self.assertEqual(audit.envelope(place, "square")[-1], 0)
        self.assertEqual(audit.envelope("slope", "alternating"), [30, 60, 50, 65, 9])
        self.assertEqual(audit.envelope("original", "alternating")[-1], 26)

    def test_local_briefing(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = outlook.run(Path(tmp))
        self.assertEqual([len(row["witnesses"]) for row in info["rows"]], [2, 4, 4])
        self.assertEqual([row["second"] for row in info["rows"][1:]], [1, 2])
        self.assertEqual(len(set(info["editions"])), 3)
        self.assertFalse(info["rankEligible"])
