"""Cross-version categories are independent and keyed by public identity and route."""

import csv
import json
import re
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from strength.band_sections import anchor
from strength.bands import ORDER
from strength.reviews.board_checks import _tables
from strength.reviews.version_diff import (
    BOARDS,
    check_display,
    compare,
    markdown,
    read_scores,
    safe,
    snapshot,
)
from strength.storage import PUBLIC, ROOT


class PublicationDiffTests(unittest.TestCase):
    def setUp(self):
        self.old = dict(
            rev="a",
            version={},
            paths={"id": "Rankings/甲.md"},
            notes={"id": {"overview": "原评", "tiers": {"1": "原理由"}}},
            documents={
                "id": "## 详细评价\n原评\n\n<!-- strength_leaderboards:start -->\n甲\n<!-- strength_leaderboards:end -->"
            },
            boards=dict.fromkeys(BOARDS, "same"),
            scores={
                ("id", "原书", "1", "采用"): dict(
                    score=40.0, band="B", percentile=(49.0, 52.0, 0.0), environment="标准"
                )
            },
            measurements={("id", "same", "1"): {"A": 40.1, "review": {"档位": "B"}}},
        )
        self.new = deepcopy(self.old)
        self.new["rev"] = "b"

    def test_layout_only_and_unrecognized_changes_are_distinct(self):
        self.assertFalse(compare(self.old, self.new)["changes"])
        self.new["documents"]["id"] = self.old["documents"]["id"].replace("甲", "乙")
        self.new["boards"][BOARDS[0]] = "new"
        output = compare(self.old, self.new)
        self.assertEqual(output["boards"], [BOARDS[0]])
        self.assertEqual(list(output["changes"]["id"]), ["display"])
        self.new["documents"]["id"] += "\n## 新的测算表\n正文变化\n"
        self.assertEqual(list(compare(self.old, self.new)["changes"]["id"]), ["other"])

    def test_only_the_signed_table_directory_is_presentation(self):
        for snap, edition in ((self.old, "old"), (self.new, "new")):
            snap["version"]["edition"] = edition
            snap["documents"]["id"] += f"\n## 定位与规则依据\n[表](../../data/strength/score-tables/{edition}/表.csv#T2)"
        self.assertEqual(compare(self.old,self.new)["counts"]["display"], 1)
        for edit in ("表.csv#T3", "其他.csv#T2", "../old/表.csv#T2"):
            changed=deepcopy(self.new)
            changed["documents"]["id"]=changed["documents"]["id"].replace("表.csv#T2",edit)
            self.assertEqual(compare(self.old,changed)["counts"]["review"], 1)
        self.new["documents"]["id"]=self.new["documents"]["id"].replace("/new/", "/unrelated/")
        self.assertEqual(compare(self.old,self.new)["counts"]["review"], 1)

    def test_measured_and_text_edits_are_not_hidden_by_formatting(self):
        self.new["notes"]["id"]["tiers"]["1"] = "新理由"
        self.new["documents"]["id"] = self.old["documents"]["id"].replace("原评", "新评")
        self.new["scores"]["id", "原书", "1", "采用"].update(
            score=40.00001, band="B+", percentile=(50.0, 52.0, 0.0), environment="设定"
        )
        self.new["measurements"]["id", "same", "1"] = {"A": 40.2, "review": {"档位": "B+"}}
        r = compare(self.old, self.new)
        self.assertEqual(
            set(r["changes"]["id"]),
            {"score", "band", "percentile", "environment", "review", "batch", "measurements"},
        )
        self.assertEqual(r["counts"]["review"], 1)
        self.assertEqual(r["changes"]["id"]["review"][0], ["T1", "原理由", "新理由"])
        self.assertIn("40.00001", markdown(r))
        self.new["documents"]["id"] = self.old["documents"]["id"].replace("甲", "乙")
        self.assertEqual(compare(self.old, self.new)["counts"]["display"], 0)

    def test_added_routes_and_changed_sources_are_not_merged(self):
        self.new["scores"]["id", "关联出版物", "1", "采用"] = next(iter(self.new["scores"].values()))
        self.new["paths"]["id"] = "Rankings/改名.md"
        self.new["paths"]["more"] = "Rankings/新稿.md"
        r = compare(self.old, self.new)
        self.assertEqual(r["added"], ["more"])
        self.assertEqual(set(r["changes"]["id"]), {"coverage", "sources"})
        self.assertEqual(compare(self.new, self.old)["removed"], ["more"])

    def test_stale_headline_is_not_just_formatting(self):
        docs = {"id": "| Tier 1（1-4） | B | 40.000 | P49.0 | — | 说明 |"}
        check_display(docs, self.old["scores"], 1)
        for bad in ("| C | 40.000 | P49.0 |", "| B | 40.001 | P49.0 |", "| B | 40.000 | P49.1 |"):
            with self.assertRaises(ValueError):
                check_display(
                    {"id": docs["id"].replace("| B | 40.000 | P49.0 |", bad)}, self.old["scores"], 1
                )

    def test_duplicate_or_unsafe_input_cannot_pass(self):
        for p in (
            "homebrews/Rankings/a.md",
            "Rankings/../homebrews/a.md",
            "Rankings/../../b",
            "Rankings/a\nb",
            "Rankings/C:\\file",
        ):
            with self.assertRaises(ValueError):
                safe(p)
        text = "身份,路线,Tier,采用或对照,未舍入综合分,综合档位,官方同阶P,公开同阶P,超出官方边界的有符号分差,环境\n"
        row = "甲,原书,1,采用,40,S,80,90,0,标准\n"
        with self.assertRaises(ValueError):
            read_scores(text + row + row)
        with self.assertRaises(ValueError):
            read_scores(text + row.replace("40", "nan"))

    def test_actual_publication_includes_all_variants_once(self):
        snap = snapshot("WORKTREE")
        self.assertEqual(len(snap["measurements"]) * 2, len(snap["scores"]))
        self.assertEqual({k[0] for k in snap["measurements"]}, set(snap["paths"]))
        self.assertFalse(compare(snap, snap)["changes"])


class GroupingChecks(unittest.TestCase):
    def test_heading_count_and_band_must_match(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "tier.md"
            body = "## 官方子职\n\n#### S+ 档（1 项）\n\n| T2 | S+ | 56.988 · P100.0 | 角色 | 来源 |\n"
            path.write_text(body, encoding="utf8")
            self.assertEqual(len(_tables(path)["官方子职", 2]), 1)
            for invalid in (
                body.replace("1 项", "2 项"),
                body.replace("| S+ |", "| A |"),
                body + body.split("\n", 1)[1],
            ):
                path.write_text(invalid, encoding="utf8")
                with self.assertRaises(ValueError):
                    _tables(path)

    def test_cross_source_pages_and_csv_show_each_grade_once_without_places(self):
        version = json.loads((PUBLIC / "current.json").read_bytes())["release"]
        for t in range(1, 5):
            with (PUBLIC / "score-tables" / version / f"T{t}-子职.csv").open(encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                self.assertNotIn("顺序", reader.fieldnames)
                rows = list(reader)
            page = (ROOT / f"docs/work-notes/overall-percentiles/清单/T{t}-子职.md").read_text("utf8")
            self.assertNotIn("| 名次 |", page)
            actual = [
                x.split(" | ")
                for x in page.splitlines()
                if x.startswith("| ") and re.search(r" \| P\d+\.\d \|", x)
            ]
            self.assertEqual(len(rows), len(actual))
            self.assertEqual(
                [x[5:8] for x in actual], [[r["综合档位"], r["综合分"], r["官方同阶 P"]] for r in rows]
            )
            headings = []
            for mark in reversed(ORDER):
                n = sum(r["综合档位"] == mark for r in rows)
                if n:
                    headings.append((mark, str(n)))
                    self.assertIn(f"[{mark} {n}](#{anchor(f't{t}', mark)})", page)
                    self.assertIn(f'<a name="{anchor(f"t{t}", mark)}"></a>', page)
            self.assertEqual(re.findall(r"^#### (\S+) 档（(\d+) 项）$", page, re.M), headings)
