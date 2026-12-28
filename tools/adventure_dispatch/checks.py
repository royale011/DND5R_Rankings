"""Rebuild each digest from the prior signed adventure histories without generating new outcomes."""

import json
import sys
import unittest
from pathlib import Path

import tariff
import validate

from strength.adventure.validation import encode


class CostGate(unittest.TestCase):
    def test_no_member_or_mismatch(self):
        quote = tariff.Costs(4, 1, 0)
        self.assertEqual(tariff.plan([(10, 5)], None), ())
        self.assertEqual(tariff.plan([], quote), ())
        self.assertEqual(tariff.plan([(12, 10)], quote, compatible=False), ())

    def test_local_cost_and_fixed_overhead(self):
        # Three blocks. When lookup costs two units, only the third
        # saves anything. At break-even, keep the independent replay.
        counts = [(8, 0), (8, 2), (8, 4)]
        self.assertEqual(tariff.plan(counts, tariff.Costs(1, 2, 2)), ())
        self.assertEqual(tariff.plan(counts, tariff.Costs(1, 2, 1)), (2,))
        self.assertEqual(tariff.plan(counts, tariff.Costs(1, 1, 0)), (1, 2))
        self.assertEqual(tariff.plan(counts, tariff.Costs(0, 0, 0)), ())

    def test_bad_clock_or_impossible_prefix_is_not_free_work(self):
        for value in (-1, float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                tariff.Costs(1, value, 0)
        for item in [(0, 0), (3, 4), (1, -1), (4, 1.5), (True, False)]:
            with self.assertRaises(ValueError):
                tariff.plan([item], tariff.Costs(1, 0, 0))
        with self.assertRaises(ValueError):
            tariff.calibrate(10, 0, 10, 5, 2, 5)

    def test_probe_price_includes_work_not_done(self):
        self.assertEqual(
            tariff.calibrate(30, 30, 50, 43, 11, 4, 0), tariff.Costs(1, 1, 0)
        )


class SignedRuns(unittest.TestCase):
    def test_no_history_was_transferred_to_a_different_team(self):
        report = validate.report(FOLDER)
        self.assertEqual(encode(report), (FOLDER / "summary.json").read_bytes())
        self.assertFalse(report["rankEligible"])
        observations = report["outcomes"]
        self.assertEqual(
            sum(v["new"] for v in observations["2A"]["lanes"].values()), 62
        )
        for day in ("2E", "doors"):
            self.assertEqual(
                sum(v["new"] for v in observations[day]["lanes"].values()),
                validate.EXPECTED[day],
            )
        timing = json.loads((FOLDER / "times.json").read_bytes())
        altered = timing["raw"]
        altered["2A"]["read"]["shared"] += 1
        with self.assertRaises(ValueError):
            validate.proofbook(altered)


if __name__ == "__main__":
    FOLDER = (
        Path(sys.argv.pop(1))
        if len(sys.argv) > 1 and Path(sys.argv[1]).is_dir()
        else validate.PUBLIC
    )
    unittest.main()
