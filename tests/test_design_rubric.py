from __future__ import annotations

from contextlib import redirect_stdout
from copy import deepcopy
import io
from pathlib import Path
import unittest
from unittest.mock import patch

from tools.audit_design_scores import (
    ACTIVE_DESIGN_RUBRIC_VERSION,
    DESIGN_ITEMS,
    DESIGN_RANK_ORDER,
    DESIGN_REVIEW_MARKER,
    DESIGN_UNRATED_STATUS,
    LEGACY_DEFAULT_DESIGN_RUBRIC_VERSION,
    MANIFEST,
    MissingDesignSection,
    _design_rubric_metadata,
    design_rank_sort_key,
    extract_design_rows,
    main,
    parse_design_review_text,
    require_single_design_rubric_version,
)


V1 = "design-rubric-v1.0"
V2 = "design-rubric-v2.0"
V21 = "design-rubric-v2.1"


def table(
    version: str | None = None,
    *,
    items: tuple[str, ...] = DESIGN_ITEMS,
    rank: str = "A",
    reason: str | None = None,
    heading: str = "设计相关评分",
) -> str:
    marker = DESIGN_REVIEW_MARKER.format(version=version) + "\n" if version else ""
    rows = "\n".join(
        f"| {item} | {rank} | {reason if reason is not None else item + '的当前证据。'} |"
        for item in items
    )
    return (
        f"## {heading}\n\n{marker}"
        "| 项目 | 评分 | 具体理由 |\n"
        "|---|---|---|\n"
        f"{rows}\n"
    )


class DesignRubricTests(unittest.TestCase):
    def test_old_manifest_fallback_and_current_metadata(self) -> None:
        old = deepcopy(MANIFEST)
        keys = (
            "active_design_rubric_version",
            "legacy_default_design_rubric_version",
            "design_review_marker",
            "design_rubric_versions",
            "design_unrated_status",
        )
        for key in keys:
            old.pop(key, None)
        metadata = _design_rubric_metadata(old)
        current = deepcopy(old)
        current.update(metadata)
        self.assertEqual(_design_rubric_metadata(current), metadata)
        self.assertEqual(metadata["active_design_rubric_version"], V2)
        self.assertEqual(metadata["legacy_default_design_rubric_version"], V1)
        self.assertEqual(ACTIVE_DESIGN_RUBRIC_VERSION, MANIFEST.get("active_design_rubric_version", V2))
        self.assertIn(ACTIVE_DESIGN_RUBRIC_VERSION, (V2, V21))
        self.assertEqual(LEGACY_DEFAULT_DESIGN_RUBRIC_VERSION, V1)
        for key, value in (
            ("active_design_rubric_version", V1),
            ("design_rubric_versions", [V1, V2, "design-rubric-v3.0"]),
            ("design_unrated_status", "F"),
        ):
            with self.subTest(key=key):
                broken = deepcopy(current)
                broken[key] = value
                with self.assertRaisesRegex(ValueError, key):
                    _design_rubric_metadata(broken)

    def test_metadata_accepts_supported_active_versions_and_rejects_inconsistency(self) -> None:
        for active, versions in (
            (V2, [V1, V2]),
            (V2, [V1, V2, V21]),
            (V21, [V1, V2, V21]),
        ):
            manifest = deepcopy(MANIFEST)
            manifest.update(active_design_rubric_version=active, design_rubric_versions=versions)
            with self.subTest(active=active, versions=versions):
                metadata = _design_rubric_metadata(manifest)
                self.assertEqual(metadata["active_design_rubric_version"], active)
                self.assertEqual(metadata["design_rubric_versions"], versions)
        for active, versions in (
            (V21, [V1, V2]),
            (V2, [V1, V21]),
            (V21, [V1, V21, V2]),
            (V2, [V1, V2, V2]),
            ("design-rubric-v3.0", [V1, V2, V21]),
        ):
            manifest = deepcopy(MANIFEST)
            manifest.update(active_design_rubric_version=active, design_rubric_versions=versions)
            with self.subTest(active=active, versions=versions), self.assertRaisesRegex(ValueError, "inconsistent"):
                _design_rubric_metadata(manifest)

    def test_modern_version_markers_are_preserved_without_upgrading_labels(self) -> None:
        for version in (V2, V21):
            text = table(version, rank="B-")
            with self.subTest(version=version):
                review = parse_design_review_text(text)
                self.assertEqual(review.version, version)
                self.assertEqual(extract_design_rows(text), list(review.rows))
                self.assertTrue(all(row[1] == "B-" for row in review.rows))
                self.assertIn(DESIGN_REVIEW_MARKER.format(version=version), text)

    def test_v21_keeps_strict_axes_and_rejects_legacy_aliases(self) -> None:
        for text, expected in (
            (table(V21).replace("| 项目 | 评分 | 具体理由 |", "| 项目 | 评分 | 本项判断及相邻边界 |"), "unexpected ordinary design table header"),
            (table(V21, items=("综合设计质量", *DESIGN_ITEMS[1:])), "unknown ordinary design item"),
            (table(V21, items=(*DESIGN_ITEMS, "平衡性")), "unknown ordinary design item"),
            (table(V21, items=(*DESIGN_ITEMS, DESIGN_ITEMS[0])), "duplicate ordinary design item"),
        ):
            with self.subTest(expected=expected), self.assertRaisesRegex(ValueError, expected):
                parse_design_review_text(text)

    def test_unmarked_four_and_five_axes_stay_v1(self) -> None:
        for items in (DESIGN_ITEMS[:-1], DESIGN_ITEMS):
            with self.subTest(axis_count=len(items)):
                text = table(items=items, rank="S-")
                review = parse_design_review_text(text)
                self.assertEqual(review.version, V1)
                self.assertEqual(
                    review.rows,
                    tuple((item, "S-", item + "的当前证据。") for item in items),
                )
                self.assertEqual(extract_design_rows(text), list(review.rows))
                self.assertNotIn("design_rubric_version", text)

    def test_explicit_v1_preserves_legacy_four_or_five_axes(self) -> None:
        for items in (DESIGN_ITEMS[:-1], DESIGN_ITEMS):
            with self.subTest(axis_count=len(items)):
                review = parse_design_review_text(table(V1, items=items))
                self.assertEqual(review.version, V1)
                self.assertEqual(len(review.rows), len(items))

    def test_observed_legacy_header_aliases_are_v1_only(self) -> None:
        canonical_header = "| 项目 | 评分 | 具体理由 |"
        aliases = (
            "| 项目 | 评级 | 具体理由 |",
            "| 项目 | 评分 | 理由 |",
            "| 项目 | 评分 | 说明 |",
        )
        for header in aliases:
            for version in (None, V1):
                for items in (DESIGN_ITEMS[:-1], DESIGN_ITEMS):
                    with self.subTest(header=header, version=version, axes=len(items)):
                        text = table(version, items=items).replace(canonical_header, header)
                        review = parse_design_review_text(text)
                        self.assertEqual(review.version, V1)
                        self.assertEqual(extract_design_rows(text), list(review.rows))
                        self.assertEqual(len(review.rows), len(items))
                        self.assertTrue(all(row[1] == "A" for row in review.rows))
            with self.subTest(header=header), self.assertRaisesRegex(ValueError, "unexpected ordinary design table header"):
                parse_design_review_text(table(V2).replace(canonical_header, header))
        with self.assertRaisesRegex(ValueError, "unexpected ordinary design table header"):
            parse_design_review_text(table().replace(canonical_header, "| 项目 | 评级 | 理由 |"))

    def test_legacy_overall_design_alias_preserves_raw_rows(self) -> None:
        for version in (None, V1):
            for items in (DESIGN_ITEMS[:-1], DESIGN_ITEMS):
                legacy_items = ("综合设计质量", *items[1:])
                text = table(version, items=legacy_items, rank="B")
                with self.subTest(version=version, axes=len(items)):
                    review = parse_design_review_text(text)
                    self.assertEqual(review.rows[0], ("综合设计质量", "B", "综合设计质量的当前证据。"))
                    self.assertEqual(extract_design_rows(text), list(review.rows))
                    self.assertEqual(review.axis_rows[0], ("设计质量", "B", "综合设计质量的当前证据。"))
                    self.assertEqual(len(review.axis_rows), len(items))
        with self.assertRaisesRegex(ValueError, "unknown ordinary design item"):
            parse_design_review_text(table(V2, items=("综合设计质量", *DESIGN_ITEMS[1:])))

    def test_published_v1_adjacent_boundary_reason_header(self) -> None:
        canonical_header = "| 项目 | 评分 | 具体理由 |"
        legacy_header = "| 项目 | 评分 | 本项判断及相邻边界 |"
        for version in (None, V1):
            text = table(version, rank="S-").replace(canonical_header, legacy_header)
            with self.subTest(version=version):
                review = parse_design_review_text(text)
                self.assertEqual(review.version, V1)
                self.assertEqual(extract_design_rows(text), list(review.rows))
                self.assertTrue(all(row[1] == "S-" for row in review.rows))
        with self.assertRaisesRegex(ValueError, "unexpected ordinary design table header"):
            parse_design_review_text(table(V2).replace(canonical_header, legacy_header))

    def test_canonical_and_alias_design_quality_cannot_both_appear(self) -> None:
        for version in (None, V1):
            for items in (DESIGN_ITEMS[:-1], DESIGN_ITEMS):
                with self.subTest(version=version, axes=len(items)), self.assertRaisesRegex(ValueError, "duplicate ordinary design item"):
                    parse_design_review_text(table(version, items=items + ("综合设计质量",)))

    def test_legacy_balance_is_preserved_but_not_a_design_axis(self) -> None:
        for version in (None, V1):
            for items in (DESIGN_ITEMS[:-1], DESIGN_ITEMS):
                legacy_items = (*items, "平衡性")
                text = table(version, items=legacy_items, rank="B+")
                with self.subTest(version=version, axes=len(items)):
                    review = parse_design_review_text(text)
                    self.assertEqual(review.rows[-1], ("平衡性", "B+", "平衡性的当前证据。"))
                    self.assertEqual(extract_design_rows(text), list(review.rows))
                    self.assertEqual(tuple(row[0] for row in review.axis_rows), items)
                    self.assertEqual(len(review.rows), len(items) + 1)
            with self.subTest(version=version), self.assertRaisesRegex(ValueError, "duplicate ordinary design item"):
                parse_design_review_text(table(version, items=(*DESIGN_ITEMS, "平衡性", "平衡性")))
            for incomplete in (
                (*DESIGN_ITEMS[1:], "平衡性"),
                ("设计质量", "主题与能力关联度", "能力设计质量", "平衡性"),
            ):
                with self.subTest(version=version, items=incomplete), self.assertRaisesRegex(ValueError, "requires four or five design axes"):
                    parse_design_review_text(table(version, items=incomplete))
        with self.assertRaisesRegex(ValueError, "unknown ordinary design item"):
            parse_design_review_text(table(V2, items=(*DESIGN_ITEMS, "平衡性")))

    def test_cli_reason_audit_uses_overall_alias_without_reassigning_balance(self) -> None:
        items = ("综合设计质量", *DESIGN_ITEMS[1:-1], "平衡性")
        text = table(items=items, reason="同一个既有理由。")
        with patch.object(Path, "read_text", return_value=text):
            output = io.StringIO()
            with redirect_stdout(output):
                main(["--require-single-rubric", "legacy.md"])
        self.assertIn("Rows: 5", output.getvalue())
        self.assertIn("Same 设计质量 / 能力设计质量 reason: 1", output.getvalue())
        self.assertIn("Rubric\t" + V1 + "\t1", output.getvalue())

    def test_legacy_aliases_do_not_silently_rewrite_illegal_ratings(self) -> None:
        items = ("综合设计质量", *DESIGN_ITEMS[1:])
        text = table(items=items, rank="S+").replace("| 项目 | 评分 | 具体理由 |", "| 项目 | 评级 | 具体理由 |")
        with self.assertRaisesRegex(ValueError, "rank 'S\\+' is not valid"):
            parse_design_review_text(text)
        self.assertIn("| 综合设计质量 | S+ |", text)

    def test_v2_uses_same_seventeen_rank_order(self) -> None:
        self.assertEqual(len(DESIGN_RANK_ORDER), 17)
        for version in (V2, V21):
            for rank in DESIGN_RANK_ORDER:
                with self.subTest(version=version, rank=rank):
                    review = parse_design_review_text(table(version, rank=rank))
                    self.assertEqual(review.version, version)
                    self.assertEqual(len(review.rows), 5)
                    self.assertTrue(all(row[1] == rank for row in review.rows))
                    self.assertEqual(design_rank_sort_key(version, rank), DESIGN_RANK_ORDER.index(rank))

    def test_v2_requires_all_five_axes(self) -> None:
        for version in (V2, V21):
            with self.subTest(version=version), self.assertRaisesRegex(ValueError, "requires five design axes"):
                parse_design_review_text(table(version, items=DESIGN_ITEMS[:-1]))
        with self.assertRaisesRegex(ValueError, "requires four or five design axes"):
            parse_design_review_text(table(items=DESIGN_ITEMS[1:]))

    def test_duplicate_or_unknown_axes_fail(self) -> None:
        for items, expected in (
            (DESIGN_ITEMS + (DESIGN_ITEMS[0],), "duplicate"),
            (DESIGN_ITEMS[:-1] + ("未知轴",), "unknown ordinary design item"),
        ):
            with self.subTest(items=items), self.assertRaisesRegex(ValueError, expected):
                parse_design_review_text(table(V2, items=items))

    def test_illegal_letter_ranks_are_rejected_for_both_rubrics(self) -> None:
        for version in (None, V1, V2, V21):
            for rank in ("S+", "S++", "EX", "E-", "", "A/B"):
                with self.subTest(version=version, rank=rank):
                    with self.assertRaisesRegex(ValueError, "is not valid"):
                        parse_design_review_text(table(version, rank=rank))

    def test_v2_unrated_requires_reason_and_is_excluded_from_sorting(self) -> None:
        reason = "未取得第15级正式特性原文，无法核对成长接口。"
        for version in (V2, V21):
            review = parse_design_review_text(table(version, rank=DESIGN_UNRATED_STATUS, reason=reason))
            with self.subTest(version=version):
                self.assertEqual(review.version, version)
                self.assertTrue(all(row[1:] == (DESIGN_UNRATED_STATUS, reason) for row in review.rows))
                with self.assertRaisesRegex(ValueError, "cannot be sorted"):
                    design_rank_sort_key(version, DESIGN_UNRATED_STATUS)
            for rank in (DESIGN_UNRATED_STATUS, "A"):
                with self.subTest(version=version, rank=rank), self.assertRaisesRegex(ValueError, "empty 具体理由"):
                    parse_design_review_text(table(version, rank=rank, reason="   "))
        with self.assertRaisesRegex(ValueError, "is not valid"):
            parse_design_review_text(table(rank=DESIGN_UNRATED_STATUS, reason=reason))

    def test_unknown_conflicting_and_malformed_markers_fail(self) -> None:
        good_marker = DESIGN_REVIEW_MARKER.format(version=V2)
        examples = (
            (table("design-rubric-v3.0"), "unknown design rubric version"),
            (table(V2).replace(good_marker, DESIGN_REVIEW_MARKER.format(version=V1) + "\n" + good_marker), "multiple/conflicting"),
            (table(V2).replace(good_marker, good_marker + "\n" + good_marker), "multiple/conflicting"),
            (table(V2).replace(good_marker, "<!-- design_rubric_version: -->"), "malformed"),
            (table(V2).replace(good_marker, "<!-- design_rubric_version: design-rubric-v2.0"), "malformed"),
            (table(V2).replace("design_rubric_version:", "design_rubric_version :"), "malformed"),
            (table(V2).replace("design_rubric_version:", "design_rubric_version: "), "noncanonical"),
        )
        for text, expected in examples:
            with self.subTest(expected=expected), self.assertRaisesRegex(ValueError, expected):
                extract_design_rows(text)

    def test_marker_cannot_float_outside_or_after_its_table(self) -> None:
        marker = DESIGN_REVIEW_MARKER.format(version=V2)
        examples = (
            (marker + "\n" + table(), "outside ordinary"),
            (table() + "\n" + marker + "\n", "immediately precede"),
            (table(V2).replace(marker, marker + "\n说明文字。"), "immediately precede"),
            (table(V2).replace(marker, "说明文字。" + marker), "own line"),
            (table() + "\n## 其他评价\n" + marker + "\n", "outside ordinary"),
        )
        for text, expected in examples:
            with self.subTest(expected=expected), self.assertRaisesRegex(ValueError, expected):
                parse_design_review_text(text)

    def test_personal_and_history_tables_never_set_ordinary_version(self) -> None:
        for heading in ("设计相关评分 - 个人期望", "设计相关评分 - 历史版本价值"):
            for version in (None, V2):
                with self.subTest(heading=heading, version=version):
                    supplementary = table(version, heading=heading, rank="S")
                    self.assertEqual(extract_design_rows(supplementary), [])
                    with self.assertRaises(MissingDesignSection):
                        parse_design_review_text(supplementary)
                    ordinary = parse_design_review_text(table(items=DESIGN_ITEMS[:-1]) + supplementary)
                    self.assertEqual(ordinary.version, V1)
                    self.assertEqual(len(ordinary.rows), 4)
                    self.assertTrue(all(row[1] == "A" for row in ordinary.rows))
                    preceding = parse_design_review_text(supplementary + table(V2))
                    self.assertEqual(preceding.version, V2)
                    self.assertTrue(all(row[1] == "A" for row in preceding.rows))

    def test_bad_supplementary_markers_are_not_silently_borrowed(self) -> None:
        heading = "设计相关评分 - 个人期望"
        marker = DESIGN_REVIEW_MARKER.format(version=V2)
        for supplementary, expected in (
            (table("unknown", heading=heading), "unknown design rubric version"),
            (table(V2, heading=heading).replace(marker, marker + "\n" + marker), "immediately precede"),
            (table(V2, heading=heading).replace(marker, marker + "\n说明。"), "immediately precede"),
        ):
            with self.subTest(expected=expected), self.assertRaisesRegex(ValueError, expected):
                parse_design_review_text(table() + supplementary)

    def test_table_shape_and_disconnected_rows_are_rejected(self) -> None:
        examples = (
            (table(V2).replace("|---|---|---|", "|--|---|---|"), "separator"),
            (table(V2).replace("| 主题 | A |", "| 主题 | A | extra |"), "three cells"),
            (table(V2).replace("| 结构成熟度", "\n| 结构成熟度"), "stray table rows"),
            (table() + table(), "multiple ordinary"),
        )
        for text, expected in examples:
            with self.subTest(expected=expected), self.assertRaisesRegex(ValueError, expected):
                parse_design_review_text(text)

    def test_crlf_headers_prose_and_escaped_pipes_remain_compatible(self) -> None:
        text = table(V2, reason=r"目标与资源的接口已核对\|次要成本仍需说明。")
        text = text.replace("\n\n", "\n\n本表使用当前正文。\n\n", 1)
        text = text.replace("| 项目 | 评分 |", "| 设计项 | 等级 |")
        review = parse_design_review_text(text.replace("\n", "\r\n"))
        self.assertEqual(review.version, V2)
        self.assertEqual(len(review.rows), 5)
        self.assertIn(r"\|", review.rows[0][2])

    def test_fenced_examples_do_not_create_tables_or_markers(self) -> None:
        for fence in ("```markdown", "~~~markdown"):
            closing = fence[:3]
            example = fence + "\n" + table("unknown") + closing + "\n"
            self.assertEqual(extract_design_rows(example), [])
            review = parse_design_review_text(example + table(items=DESIGN_ITEMS[:-1]))
            self.assertEqual(review.version, V1)
            self.assertEqual(len(review.rows), 4)

    def test_pool_rejects_mixed_or_unknown_rubric_versions(self) -> None:
        self.assertIsNone(require_single_design_rubric_version([], "empty"))
        self.assertEqual(require_single_design_rubric_version([V2, V2], "v2 pool"), V2)
        with self.assertRaisesRegex(ValueError, "mixes design rubric versions"):
            require_single_design_rubric_version([V1, V2], "mixed pool")
        with self.assertRaisesRegex(ValueError, "unknown design rubric versions"):
            require_single_design_rubric_version(["unknown"], "unknown pool")

    def test_cli_mixed_pool_fails_before_any_output(self) -> None:
        texts = {"legacy.md": table(), "v2.md": table(V2)}
        paths = list(texts)
        with patch.object(
            Path, "read_text", autospec=True,
            side_effect=lambda path, **kwargs: texts[path.name],
        ):
            output = io.StringIO()
            with redirect_stdout(output), self.assertRaisesRegex(ValueError, "mixes design rubric versions"):
                main(["--require-single-rubric", *paths])
            self.assertEqual(output.getvalue(), "")
            with redirect_stdout(output):
                main(paths)
            self.assertIn("Design-score files: 2", output.getvalue())
            self.assertIn("Rubric\t" + V1 + "\t1", output.getvalue())
            self.assertIn("Rubric\t" + V2 + "\t1", output.getvalue())

    def test_v20_v21_mixed_pool_fails_before_output_and_keeps_each_version(self) -> None:
        with self.assertRaisesRegex(ValueError, "mixes design rubric versions"):
            require_single_design_rubric_version([V2, V21], "frozen/current pool")
        texts = {"frozen.md": table(V2), "current.md": table(V21)}
        with patch.object(Path, "read_text", autospec=True, side_effect=lambda path, **kwargs: texts[path.name]):
            output = io.StringIO()
            with redirect_stdout(output), self.assertRaisesRegex(ValueError, "mixes design rubric versions"):
                main(["--require-single-rubric", *texts])
            self.assertEqual(output.getvalue(), "")
            with redirect_stdout(output):
                main([*texts])
            self.assertIn("Rubric\t" + V2 + "\t1", output.getvalue())
            self.assertIn("Rubric\t" + V21 + "\t1", output.getvalue())

    def test_cli_ignores_personal_only_files_in_single_rubric_pool(self) -> None:
        texts = {
            "legacy.md": table(items=DESIGN_ITEMS[:-1]),
            "personal.md": table(V2, heading="设计相关评分 - 个人期望"),
        }
        with patch.object(
            Path, "read_text", autospec=True,
            side_effect=lambda path, **kwargs: texts[path.name],
        ):
            output = io.StringIO()
            with redirect_stdout(output):
                main(["--require-single-rubric", *texts])
            self.assertIn("Design-score files: 1", output.getvalue())
            self.assertNotIn("Rubric\t" + V2, output.getvalue())


if __name__ == "__main__":
    unittest.main()
