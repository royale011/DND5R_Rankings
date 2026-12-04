from __future__ import annotations

from copy import deepcopy
import unittest

from tools.ranking_scale import (
    ACTIVE_OVERALL_VERSION,
    LEGACY_DEFAULT_OVERALL_VERSION,
    MANIFEST,
    _validate_manifest,
    display_overall_rank,
    overall_rank_sort_key,
    parse_overall_review_text,
    require_single_overall_version,
)


TIERS = (
    "Tier 1（1-4）",
    "Tier 2（5-10）",
    "Tier 3（11-16）",
    "Tier 4（17-20）",
)


def legacy_table(rank: str = "S+") -> str:
    rows = "\n".join(f"| {tier} | {rank} | legacy reason |" for tier in TIERS)
    return (
        "## 综合评分\n\n"
        "| 阶段 | 综合强度 | 具体理由 |\n"
        "|---|---|---|\n"
        f"{rows}\n"
    )


def v2_table(
    rank: str = "S++",
    versions: tuple[str, ...] | None = None,
    tier_count: int = 4,
    published_tier_count: int | None = None,
) -> str:
    versions = versions or (ACTIVE_OVERALL_VERSION,) * tier_count
    rows = "\n".join(
        f"| {tier} | {rank} | {version} | v2 reason |"
        for tier, version in zip(TIERS[:tier_count], versions)
    )
    count_marker = (
        f"<!-- published_tier_count: {published_tier_count} -->\n"
        if published_tier_count is not None
        else ""
    )
    return (
        count_marker
        + f"<!-- scale_version: {ACTIVE_OVERALL_VERSION} -->\n"
        "## 综合评分\n\n"
        "| 阶段 | 综合强度 | scale_version | 具体理由 |\n"
        "|---|---|---|---|\n"
        f"{rows}\n"
    )


class RankingScaleTests(unittest.TestCase):
    def test_overall_only_s_plus_plus(self) -> None:
        self.assertEqual(MANIFEST["orders"][ACTIVE_OVERALL_VERSION][0], "S++")
        self.assertNotIn("S++", MANIFEST["orders"]["functional-v1.0"])
        self.assertNotIn("S++", MANIFEST["orders"]["dpr-v1.0"])
        self.assertEqual(MANIFEST["legacy_sentinels"], {"overall-v1.0": ["EX"]})

    def test_verified_dpr_ex_and_subranks_are_scoped(self) -> None:
        self.assertEqual(MANIFEST["active_dpr_scale_version"], "dpr-v2.3")
        self.assertEqual(MANIFEST["orders"]["dpr-v2.1"], MANIFEST["orders"]["dpr-v2.2"])
        self.assertEqual(MANIFEST["orders"]["dpr-v2.2"], MANIFEST["orders"]["dpr-v2.3"])
        self.assertEqual(MANIFEST["orders"]["dpr-v2.0"], MANIFEST["orders"]["dpr-v2.1"])
        self.assertEqual(MANIFEST["orders"]["dpr-v2.1"],
                         "EX S+ S S- A+ A A- B+ B B- C+ C C- D E E- F".split())
        for version in ("overall-v2.0", "functional-v1.0", "dpr-v1.0"):
            for rank in ("EX", "B-", "C+", "C-"):
                self.assertNotIn(rank, MANIFEST["orders"][version])
        broken = deepcopy(MANIFEST)
        broken["active_dpr_scale_version"] = "dpr-v1.0"
        with self.assertRaises(ValueError):
            _validate_manifest(broken)

    def test_legacy_unmarked_table_and_ex_sentinel(self) -> None:
        review = parse_overall_review_text(legacy_table("EX"))
        self.assertEqual(review.version, LEGACY_DEFAULT_OVERALL_VERSION)
        self.assertEqual(display_overall_rank(review.version, "EX"), "legacy_EX")
        self.assertLess(
            overall_rank_sort_key(review.version, "EX"),
            overall_rank_sort_key(review.version, "S+"),
        )

        attributed = legacy_table("S").replace(
            "| 阶段 | 综合强度 | 具体理由 |",
            "| 阶段 | 综合强度 | 归因 | 具体理由 |",
        ).replace(
            "|---|---|---|",
            "|---|---|---|---|",
        ).replace(
            "| S | legacy reason |",
            "| S | 底盘维持 | legacy reason |",
        )
        attributed_review = parse_overall_review_text(attributed)
        self.assertEqual(attributed_review.rows[0].reason, "legacy reason")

    def test_v2_requires_marker_and_row_versions(self) -> None:
        review = parse_overall_review_text(v2_table())
        self.assertEqual(review.version, ACTIVE_OVERALL_VERSION)
        self.assertTrue(all(row.rank == "S++" for row in review.rows))

        no_marker = v2_table().split("\n", 1)[1]
        with self.assertRaisesRegex(ValueError, "unexpected 综合评分 header"):
            parse_overall_review_text(no_marker)

        attributed = v2_table("S+").replace(
            "| 阶段 | 综合强度 | scale_version | 具体理由 |",
            "| 阶段 | 综合强度 | scale_version | 归因 | 具体理由 |",
        ).replace(
            "|---|---|---|---|",
            "|---|---|---|---|---|",
        ).replace(
            "| overall-v2.0 | v2 reason |",
            "| overall-v2.0 | 子职推升 | v2 reason |",
        )
        attributed_review = parse_overall_review_text(attributed)
        self.assertEqual(attributed_review.rows[0].reason, "v2 reason")

    def test_mixed_row_versions_fail(self) -> None:
        versions = (
            ACTIVE_OVERALL_VERSION,
            ACTIVE_OVERALL_VERSION,
            LEGACY_DEFAULT_OVERALL_VERSION,
            ACTIVE_OVERALL_VERSION,
        )
        with self.assertRaisesRegex(ValueError, "mixed row scale_version"):
            parse_overall_review_text(v2_table(versions=versions))

    def test_mixed_pool_versions_fail(self) -> None:
        with self.assertRaisesRegex(ValueError, "mixes overall scale versions"):
            require_single_overall_version(
                [ACTIVE_OVERALL_VERSION, LEGACY_DEFAULT_OVERALL_VERSION],
                "test pool",
            )

    def test_formally_capped_review_uses_contiguous_prefix(self) -> None:
        partial = v2_table(tier_count=2, published_tier_count=2)
        review = parse_overall_review_text(partial)
        self.assertEqual([row.tier for row in review.rows], list(TIERS[:2]))
        self.assertIsNone(review.row_for_tier(TIERS[2]))

        with self.assertRaisesRegex(ValueError, "published_tier_count"):
            parse_overall_review_text(v2_table(tier_count=2))

        with self.assertRaisesRegex(ValueError, "must be 1-3"):
            parse_overall_review_text(
                v2_table(tier_count=4, published_tier_count=4)
            )

        noncontiguous = v2_table().replace(
            f"| {TIERS[1]} | S++ | {ACTIVE_OVERALL_VERSION} | v2 reason |\n",
            "",
        )
        with self.assertRaisesRegex(ValueError, "contiguous Tier prefix"):
            parse_overall_review_text(noncontiguous)

    def test_marker_position_and_canonical_form_are_strict(self) -> None:
        separated = v2_table().replace(
            f"<!-- scale_version: {ACTIVE_OVERALL_VERSION} -->\n## 综合评分",
            f"<!-- scale_version: {ACTIVE_OVERALL_VERSION} -->\n\n## 综合评分",
        )
        with self.assertRaisesRegex(ValueError, "immediately before"):
            parse_overall_review_text(separated)

        noncanonical = v2_table().replace("scale_version:", "scale_version: ")
        with self.assertRaisesRegex(ValueError, "noncanonical"):
            parse_overall_review_text(noncanonical)

    def test_duplicate_section_unknown_tier_and_bad_cells_fail(self) -> None:
        duplicate = v2_table() + "\n## 综合评分\n"
        with self.assertRaisesRegex(ValueError, "multiple ## 综合评分"):
            parse_overall_review_text(duplicate)

        unknown_tier = v2_table().replace(TIERS[3], "Tier Four（17-20）")
        with self.assertRaisesRegex(ValueError, "unknown 综合评分 Tier"):
            parse_overall_review_text(unknown_tier)

        unescaped_pipe = v2_table().replace("v2 reason", "bad | reason", 1)
        with self.assertRaisesRegex(ValueError, "cells, expected"):
            parse_overall_review_text(unescaped_pipe)

    def test_manifest_and_public_display_fail_closed(self) -> None:
        broken = deepcopy(MANIFEST)
        broken["orders"]["dpr-v1.0"] = [
            "S++",
            *broken["orders"]["dpr-v1.0"],
        ]
        with self.assertRaisesRegex(ValueError, "locked sequence|not legal"):
            _validate_manifest(broken)

        extra_namespace = deepcopy(MANIFEST)
        extra_namespace["orders"]["overall-v999"] = ["A"]
        with self.assertRaisesRegex(ValueError, "unexpected=.*overall-v999"):
            _validate_manifest(extra_namespace)

        with self.assertRaisesRegex(ValueError, "not valid"):
            display_overall_rank(ACTIVE_OVERALL_VERSION, "EX")
        with self.assertRaisesRegex(ValueError, "unknown overall scale versions"):
            require_single_overall_version(["overall-v999"], "test pool")

    def test_ex_is_not_a_v2_rank(self) -> None:
        with self.assertRaisesRegex(ValueError, "not valid"):
            parse_overall_review_text(v2_table("EX"))


if __name__ == "__main__":
    unittest.main()
