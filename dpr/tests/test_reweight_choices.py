import csv
import gzip
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from dpr.audit_publication import AuditError
from dpr.resource_matrix.model import CN, LANES
from dpr.resource_matrix.subclasses.__main__ import measure_subject
from dpr.reweight_choices import reweight, write_comparison


class ReweightChoicesTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.options = ["双持", "单手盾"]
        with gzip.open(self.folder / "profiles.csv.gz", "wt", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(("身份", "等级", "分项", "配置", "中央权重", "条件未舍入%"))
            for lv in range(1, 21):
                for lane in LANES:
                    for option, weight, damage in zip(self.options, (.4, .6), (20, 10)):
                        w.writerow(("Paladin", lv, CN[lane], option, weight, damage))
        with (self.folder / "tiers.csv").open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(("身份", "Tier", "分项", "查档用未舍入%"))
            for tier in range(1, 5):
                for lane in LANES:
                    w.writerow(("Paladin", tier, CN[lane], 14))

    def weights(self, entries):
        path = self.folder / "adoption.csv"
        with path.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(("身份", "等级", "固定配置", "采用权重"))
            for option, weight in entries:
                w.writerow(("Paladin", 1, option, weight))
        return path

    def test_reweights_same_card_across_six_lanes_then_averages_levels(self):
        result = reweight(self.folder, self.weights(zip(self.options, (0, 1))))
        self.assertEqual(len(result), 24)
        for who, tier, lane, original, updated, difference, *_ in result:
            self.assertEqual(original, 14)
            self.assertEqual(updated, 13 if tier == 1 else 14)
            self.assertEqual(difference, -1 if tier == 1 else 0)

    def test_requires_all_paid_choices_and_cannot_assign_weight_to_unmeasured_build(self):
        for options in ([('双持', 1)], [('双持', .5), ('从未测量', .5)], [('双持', -.1), ('单手盾', 1.1)]):
            with self.subTest(options=options), self.assertRaises(AuditError):
                reweight(self.folder, self.weights(options))

    def test_repeats_comparison_without_overwriting_measurement(self):
        result = reweight(self.folder)
        path = self.folder / "comparison.csv"
        write_comparison(path, result)
        saved = path.read_bytes()
        write_comparison(path, result)
        self.assertEqual(path.read_bytes(), saved)
        with self.assertRaises(AuditError):
            write_comparison(self.folder / "tiers.csv", result)


class SelectedSubclassTests(unittest.TestCase):
    @patch("dpr.resource_matrix.subclasses.__main__.compute", side_effect=AssertionError("unexpected reroll"))
    def test_completed_level_can_supply_one_version_and_its_chassis(self, _):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            key = "Cleric/Arcana Domain/AU"
            source = {"Cleric": {"base": 1}, key: {"selected": 2}, "Cleric/Other/XPHB": {"other": 3}}
            (folder / "Cleric-17-all.json").write_text(json.dumps(source), encoding="utf-8")
            task = ("Cleric", 17, 256, 8192, 1, folder, folder, (key, "Arcana Domain", "Cleric", folder))
            result = Path(measure_subject(task))
            self.assertEqual(json.loads(result.read_text(encoding="utf-8")), {k: source[k] for k in ("Cleric", key)})
            self.assertEqual(measure_subject(task), str(result))

    @patch("dpr.resource_matrix.subclasses.__main__.compute", side_effect=AssertionError("unexpected reroll"))
    def test_knight_uses_the_true_fighter_as_its_comparison(self, _):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            key = "Fighter/Eldritch Knight/XPHB"
            (folder / "EldritchKnight-8-all.json").write_text('{"EldritchKnight": 9}', encoding="utf-8")
            (folder / "Fighter-8-all.json").write_text('{"Fighter": 5}', encoding="utf-8")
            task = ("EldritchKnight", 8, 256, 8192, 1, folder, folder, (key, "Eldritch Knight", "Fighter", folder))
            result = json.loads(Path(measure_subject(task)).read_text(encoding="utf-8"))
            self.assertEqual(result, {"Fighter": 5, key: 9})
