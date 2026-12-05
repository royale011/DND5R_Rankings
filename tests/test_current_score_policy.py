"""Published weights, exact regression examples, and interpretation of paired observations."""

from __future__ import annotations
import csv
import json
import math
import unittest
from pathlib import Path

from strength import repeatability
from strength.bands import band, label, EX, ORDER, CUTS
from strength.editorial import scored_overall
from strength.contracts import GROUP_WEIGHTS, TEAMS
from strength.formal_measures import minimum_folder
from strength.percentiles import REFERENCE_ID, official_position
from strength.policy import Policy
from strength.release import hydrate
from strength.scoring import Scores
from strength.storage import PUBLIC, ROOT, checksum
from tools.ranking_scale import BAND_MARKER, SCORE_VERSION, V1_CUTS, parse_overall_review_text


class CurrentScorePolicy(unittest.TestCase):
    def test_all_tier_layouts_match_the_published_weight_budget(self):
        weights = {"days": 0.5, "damage": 0.1, "field": 0.22, "control": 0.18}
        self.assertEqual(GROUP_WEIGHTS, weights)
        source = ROOT / ".codex/skills/official-dnd-ranking-review/references/ranking-scale.json"
        manifest = json.loads(source.read_bytes())
        self.assertEqual(manifest["score_policy"]["group_weights"], weights)
        self.assertEqual(manifest["score_policy"]["teams"], dict(zip(TEAMS, Policy().teams)))
        self.assertEqual(manifest["active_score_format"], SCORE_VERSION)
        declared = manifest["dual_environment"]
        self.assertEqual([declared[k] for k in ("day", "damage", "field", "shared")], list(weights.values()))
        for bank in repeatability.banks(minimum_folder()):
            for t, layout in set((row[1], row[4]) for row in bank.rows):
                coords = bank.layouts[layout]
                for policy in (Policy(), Policy.from_dict({"groups": {"days": 0.35, "control": 0.33}})):
                    coefficients = policy.weights(t, coords)
                    for g, expected in (weights | policy.groups).items():
                        # Increase just this group's delivery by one point on every task.
                        observed = math.fsum(
                            w for (_, group, _), w in zip(coords, coefficients, strict=True) if group == g
                        )
                        self.assertAlmostEqual(observed, expected, places=12)
                    self.assertAlmostEqual(math.fsum(coefficients), 1, places=12)

    def test_frozen_policy_to_scores_examples(self):
        example = json.loads((Path(__file__).parent / "fixtures/score-policy.json").read_bytes())
        folder = hydrate(PUBLIC, ("baseline.sqlite3", "score-basis.sqlite3"), version=example["edition"])
        self.assertEqual(checksum(folder / "release.json"), example["manifest"])
        self.assertEqual(example["reference"], REFERENCE_ID)
        bank = Scores(folder)
        for case in example["cases"]:
            results = bank.evaluate(Policy.from_dict(case["policy"]))
            for row in case["expected"]:
                k, t = row["subject"], row["tier"]
                e = results[k, t].primary
                with self.subTest(policy=case["policy"], key=k, tier=t):
                    self.assertEqual(e.environment, row["environment"])
                    self.assertEqual(e.cap_start, row["cap"])
                    for group, v in row["contributions"].items():
                        self.assertAlmostEqual(e.contributions[group], v, places=10)
                    for a, b in zip(row["party_pp"], e.party_pp, strict=True):
                        self.assertAlmostEqual(a, b, places=10)
                    for key, x in (
                        ("net_pp", e.net_pp),
                        ("straight", e.straight),
                        ("score", e.continuous),
                        ("official_p", official_position(t, e.continuous)),
                    ):
                        self.assertAlmostEqual(x, row[key], places=10)

    def test_held_out_batches_recreate_both_teams_and_the_published_scores(self):
        folder = minimum_folder()
        report = repeatability.publish(folder, check=True)
        self.assertEqual(report["stages"], len(repeatability.ranges(folder)))
        self.assertGreater(sum(x["reversed_pairs"] for x in report["by_tier"].values()), 0)
        self.assertEqual(repeatability.ranges(folder)["Fighter", 2], "50.165–50.186")

    def test_formal_score_format_and_letter_compatibility_are_separate(self):
        f = ROOT / "Rankings/武僧/README.md"
        text = f.read_text("utf8")
        doc = parse_overall_review_text(text)
        self.assertEqual(doc.version, SCORE_VERSION)
        self.assertTrue(
            all(r.rank in ORDER and r.score is not None and r.percentile is not None for r in doc.rows)
        )
        # Both previous unbanded numerical headers are read-only.
        import re

        with self.assertRaises(ValueError):
            parse_overall_review_text(text.replace(SCORE_VERSION, "score-percentile-v1"))
        legacy = text.replace(BAND_MARKER + "\n","").replace("阶段 | 综合档位 | 综合分 |", "阶段 | 综合分 |", 1)
        start = legacy.index("## 综合评分\n")
        block = legacy[start:].split("\n## ", 1)[0]
        old = block.replace("| --- | --- | --- | --- | --- | --- |", "| --- | --- | --- | --- | --- |")
        old = re.sub(r"(?m)^(\| Tier [1-4]（[^）]+） \|) [^|]+ \|", r"\1", old)
        for version in ("score-percentile-v1", "overall-v2.0"):
            previous = parse_overall_review_text(legacy.replace(block, old).replace(SCORE_VERSION, version).replace(REFERENCE_ID, "official-subclasses-equal-class-2026-12-04-v1"))
            self.assertTrue(all(r.rank is None for r in previous.rows))
            self.assertEqual([r.score for r in previous.rows], [r.score for r in doc.rows])
        with self.assertRaises(ValueError):
            parse_overall_review_text(text.replace("<!-- percentile_reference: " + REFERENCE_ID + " -->", ""))
        folder = minimum_folder()
        named = "named-builds-" + checksum(folder / "build-score-basis.sqlite3")[:16]
        for name in (folder.name, named):
            for file in (PUBLIC / "score-tables" / name).glob("*.csv"):
                with file.open(encoding="utf-8-sig", newline="") as stream:
                    header = next(csv.reader(stream))
                if any("综合分" in c for c in header):
                    self.assertTrue(any("综合档位" in c for c in header), file.name)
                    self.assertTrue(any("官方同阶 P" in c for c in header), file.name)

    def test_only_first_tier_c_plus_changed_from_the_four_batch_audit(self):
        from strength.bands import band_at
        from strength.holdout_report import archived_band
        from tools.ranking_scale import V1_BAND_MARKER

        self.assertEqual(
            [(t, ORDER[j + 2], a, b)
             for t, (old, new) in enumerate(zip(V1_CUTS, CUTS, strict=True), 1)
             for j, (a, b) in enumerate(zip(old, new, strict=True)) if a != b],
            [(1, "C+", 31.5, 33.5)],
        )
        self.assertEqual(band_at(1, 41.6, 31.5), "C")
        self.assertEqual(band_at(1, 41.6, math.nextafter(33.5, 0)), "C")
        self.assertEqual(band_at(1, 41.6, 33.5), "C+")
        self.assertEqual(archived_band(1, 41.6, 31.5), "C+")
        # The v1 label is still valid for the original release, only with its own marker.
        doc = scored_overall([(1, 41.614148175621764, 41.614148175621764, "分界复核")], "signed")
        header = "<!-- strength_edition: signed -->\n"
        self.assertIn("| C | 41.614 | P33.1 |", doc)
        old = doc.replace("| C | 41.614 |", "| C+ | 41.614 |")
        self.assertEqual(parse_overall_review_text(header + old.replace(BAND_MARKER, V1_BAND_MARKER)).rows[0].band_label, "C+")
        with self.assertRaises(ValueError):
            parse_overall_review_text(header + old)

    def test_band_boundaries_and_independent_ex(self):
        from unittest.mock import patch

        from strength.bands import band_at
        for t,edges in enumerate(CUTS,1):
            self.assertEqual(band_at(t,40,0), "D")
            self.assertEqual(band_at(t,40,math.nextafter(0,1)), "D+")
            for i,cut in enumerate(edges):
                with patch("strength.bands.official_position",return_value=math.nextafter(cut,0)):
                    self.assertEqual(band(t,40),ORDER[i+1])
                with patch("strength.bands.official_position",return_value=cut):
                    self.assertEqual(band(t,40),ORDER[i+2])
        for t, cut in enumerate(EX, 1):
            self.assertEqual(band(t, cut), "EX")
            self.assertEqual(band(t, math.nextafter(cut, 0)), "S+")
            self.assertEqual(label(t, cut, provisional=True), "EX（待复核）")
            self.assertEqual(label(t, cut, (cut - 0.01, cut + 0.01)), "EX")
        self.assertEqual(band(4, 58.912), "A")
        self.assertEqual(band(4, 61.188), "S")
        self.assertEqual(label(2, 51.317923, (51.292346, 51.3435)), "B+")
        self.assertEqual(label(2, 51.859349, (51.883231,51.835467)), "A")
        self.assertEqual(label(2, 51.313921, (51.388324, 51.239518)), "B+")
        with self.assertRaises(ValueError):
            label(2, 51.31, (51.4, 51.5))

    def test_approved_band_fit_and_batch_scope(self):
        summary = repeatability.publish(minimum_folder(), check=True)
        if summary["edition"] not in ("v2.41.4-strength-602518e4ec911ddb", "v2.41.4-strength-1d3c266b34a63cca"):
            self.skipTest("This test records only the frozen calibration cohort")
        stats = list(summary["by_tier"].values())
        self.assertEqual([r["calibration_ex"] for r in stats], list(EX))
        self.assertEqual([r["batch_band_changes"] for r in stats], [76, 55, 27, 34])
        self.assertEqual([r["across_bands"] for r in stats], [144, 75, 21, 34])
        self.assertEqual(sum(r["all_reversals"] for r in stats), 4564 if summary["edition"] == "v2.41.4-strength-602518e4ec911ddb" else 4565)

    def test_reject_inconsistent_main_grade_and_wrong_version(self):
        sample = "<!-- strength_edition: signed -->\n" + scored_overall(
            [(1, 42.0, 42.0, "受评依据")], "signed"
        )
        self.assertEqual(parse_overall_review_text(sample).rows[0].rank, "B")
        for tag in ("B-", "A", "EX", "B（临界 B）", "B（临界 F）", "B（待复核）"):
            with self.assertRaises(ValueError):
                parse_overall_review_text(sample.replace("| B |", f"| {tag} |"))
