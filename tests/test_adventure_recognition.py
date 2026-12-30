import csv
import unittest
from collections import Counter
from unittest.mock import patch

from strength import table_preview
from strength.adventure import recognition_carry as shape
from strength.adventure import recognition_report as report
from strength.adventure import recognition_trials as trial


def rows(name):
    with (report.PUBLIC / (name + ".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


class Recognition(unittest.TestCase):
    def test_full_reconstruction(self):
        proof = report.verify()
        self.assertFalse(proof["rankEligible"])
        self.assertEqual(proof["runs"], {"trial": 1557, "hands": 650, "damage": 650})
        self.assertEqual(proof["grid"], {"primary": "square", "quarantined": {}})

    def test_act_on_own_danger(self):
        v = {"hp": 20, "charges": 1, "buffer": 0}
        self.assertFalse(shape.should_renew(v, 19))
        self.assertTrue(shape.should_renew(v, 20))
        self.assertFalse(shape.should_renew({**v, "charges": 0}, 30))
        self.assertFalse(shape.should_renew({**v, "buffer": 1}, 30))

    def test_comparison_clock(self):
        data = rows("fixed")
        self.assertEqual(len(data), 5120)
        grouped = {}
        for r in data:
            key = tuple(r[k] for k in (*report.KEYS, "route"))
            self.assertNotIn(r["appearance"], grouped.setdefault(key, {}))
            grouped[key][r["appearance"]] = r
        changed = 0
        for group in grouped.values():
            a, b = group["compare"], group["obvious"]
            for col in (
                "entered",
                "stage",
                "installed",
                "dead",
                "down",
                "fourth",
                "fifth",
            ):
                self.assertEqual(a[col], b[col])
            if a["entered"] == "1":
                changed += 1
                for t in ("finish", "firstAction"):
                    self.assertEqual(int(a[t]) - int(b[t]), 6)
            else:
                self.assertEqual(
                    (a["stage"], a["installed"], a["finish"]), ("no-entry", "0", "")
                )
        self.assertEqual(changed, 1038)

    def test_reference_is_shared(self):
        count = Counter()
        rows2 = rows("pairs")
        self.assertEqual(len(rows2), 4096)
        for v in rows2:
            self.assertEqual(int(v["installed"]) - int(v["reference"]), int(v["net"]))
            count[v["grid"], v["route"], v["appearance"]] += int(v["net"])
        for kind in ("obvious", "compare"):
            for key, n in {
                ("square", "hand"): 58,
                ("square", "walk"): 44,
                ("alternating", "hand"): 80,
                ("alternating", "walk"): 132,
            }.items():
                self.assertEqual(count[(*key, kind)], n)

    def test_no_combination_by_outcome(self):
        data = rows("hands")
        self.assertEqual(len(data), 1024)
        self.assertEqual(
            len({tuple(row[k] for k in report.KEYS) for row in data}), len(data)
        )
        for m, first, reached, prior, human in (
            ("square", 332, 292, 51, 80),
            ("alternating", 400, 358, 35, 8),
        ):
            block = [r for r in data if r["grid"] == m]
            self.assertEqual(len(block), 512)
            self.assertEqual(
                [
                    sum(int(r[n]) for r in block)
                    for n in ("first", "arrived", "owl_installed", "installed")
                ],
                [first, reached, prior, human],
            )
            for r in block:
                self.assertEqual(
                    int(r["aware_installed"]) - int(r["installed"]),
                    int(r["awareOverHands"]) - int(r["handsOverAware"]),
                )
                self.assertLessEqual(int(r["installed"]), int(r["reshaped"]))
                if (r["gained"] == "1" or r["lost"] == "1") and m == "square":
                    self.assertEqual(r["owlSave"], r["handSave"])

    def test_page_shows_paired_options(self):
        data = table_preview.dataset()
        self.assertEqual(set(data["recognition"]), set(data["scout"]))
        with (
            patch.object(table_preview, "sha", return_value="altered"),
            self.assertRaises(ValueError),
        ):
            table_preview.recognition(trial.PUBLIC, data["scout"], data["courier"])
        for key, orders in data["recognition"].items():
            if "/mixed/" in key:
                self.assertEqual(set(orders), {"hands", "aware"})
            else:
                self.assertEqual(orders["hand-compare"], orders["hand-obvious"])
                self.assertEqual(orders["walk-compare"], orders["walk-obvious"])
