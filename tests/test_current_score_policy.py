"""Published weights, exact regression examples, and interpretation of paired observations."""

from __future__ import annotations
import csv
import json
import math
import unittest
from pathlib import Path

from strength import repeatability
from strength.contracts import GROUP_WEIGHTS, TEAMS
from strength.formal_measures import minimum_folder
from strength.percentiles import REFERENCE_ID, official_position
from strength.policy import Policy
from strength.release import hydrate
from strength.scoring import Scores
from strength.storage import PUBLIC, ROOT, checksum
from tools.ranking_scale import SCORE_VERSION, parse_overall_review_text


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
            all(r.rank is None and r.score is not None and r.percentile is not None for r in doc.rows)
        )
        previous = parse_overall_review_text(text.replace(SCORE_VERSION, "overall-v2.0"))
        self.assertEqual(previous.rows, doc.rows)
        with self.assertRaises(ValueError):
            parse_overall_review_text(text.replace("<!-- percentile_reference: " + REFERENCE_ID + " -->", ""))
        folder = minimum_folder()
        named = "named-builds-" + checksum(folder / "build-score-basis.sqlite3")[:16]
        for name in (folder.name, named):
            for file in (PUBLIC / "score-tables" / name).glob("*.csv"):
                with file.open(encoding="utf-8-sig", newline="") as stream:
                    header = next(csv.reader(stream))
                self.assertFalse(any("档位" in c for c in header), file.name)
                if any("综合分" in c for c in header):
                    self.assertTrue(any("官方同阶 P" in c for c in header), file.name)
