"""A signed diagnostic must be reproducible, but it may never fill a missing stage."""

import json, lzma, tempfile, unittest
from pathlib import Path
from fractions import Fraction as F
from strength.adventure import day_ranges
from tools.adventure_newcomer import report, elapsed
from tools.adventure_newcomer.sheets import SUB

PUBLIC = Path(__file__).resolve().parents[1] / "docs/work-notes/newcomer-20261229"


def evidence():
    return json.loads(lzma.decompress((PUBLIC / "records.json.xz").read_bytes()))


class NewSeat(unittest.TestCase):
    def test_raw_receipts_and_reader_output(self):
        with tempfile.TemporaryDirectory() as name:
            target = Path(name)
            report.report(PUBLIC / "records.json.xz", target / "champion.md")
            elapsed.report(PUBLIC, target)
            for k in ("champion.md", "elapsed.csv", "copy.csv"):
                self.assertEqual((PUBLIC / k).read_bytes(), (target / k).read_bytes())

    def test_nothing_fills_an_unverified_day(self):
        a = evidence()
        self.assertEqual(a["admission"]["preSubclass"], 6)
        self.assertEqual(a["admission"]["schedule"][0][:2], [3, "1E"])
        with self.assertRaisesRegex(ValueError, "complete both environments"):
            day_ranges.combine(SUB, 20, "source-only-test", {"archer": F(1)}, [])
        a["rankEligible"] = True
        with self.assertRaises(ValueError):
            report.validate(a)

    def test_changed_action_or_funding_is_not_accepted(self):
        a = evidence()
        a["physical"][0]["central"] += 0.000001
        with self.assertRaises(ValueError):
            report.validate(a)
        a = evidence()
        a["field"]["variant"][0][1][0][4]["heroic"] = 999
        with self.assertRaises(ValueError):
            report.validate(a)

    def test_the_held_dice_clock_must_cover_the_other_three_runs(self):
        d = evidence()
        p = elapsed.get(PUBLIC / "progress.json")
        tasks = elapsed.summary(d, p)
        self.assertEqual(
            [r["component"] for r in tasks[:3]], ["damage13", "regular", "lean"]
        )
        self.assertLess(sum(v["accountedS"] for v in tasks), p["observed"]["readable"])
        d["pause"] = []
        with self.assertRaises(ValueError):
            elapsed.summary(d, p)

    def test_profile_cannot_substitute_another_seed(self):
        d = evidence()
        p = elapsed.get(PUBLIC / "progress.json")
        p["local"]["data"][0]["proof"] = "0" * 64
        with self.assertRaises(ValueError):
            elapsed.confirm(d, p)


if __name__ == "__main__":
    unittest.main()
