"""Checks that must run on a plain checkout without the compute hosts or a full release."""

from __future__ import annotations
from collections import Counter
from contextlib import closing
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from strength.damage import cold_regions
from strength.damage.rebuild_inputs import authored_files, selected_controls
from strength.function.core import AXES, CONTROL_TASKS, controlled_prompts
from strength.function.cold_terms import project
from strength.function.rebuild import published_terms
from strength.reviews.builds import manuscript_index
from strength.source_build import check_sources
from strength.storage import ROOT, PUBLIC, checksum


class SourceBuildTest(unittest.TestCase):
    def test_originals_resolve_all_careers_without_rendered_markdown(self):
        with closing(manuscript_index()) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM build").fetchone()[0], 15)
            rows = db.execute(
                "SELECT identity,variant,level,class_levels,source_line FROM build_level"
            ).fetchall()
            self.assertEqual(len(rows), 320)
            self.assertEqual(set(Counter((k, v) for k, v, *_ in rows).values()), {20})
            for key, variant, level, levels, line in rows:
                self.assertGreater(line, 0)
                self.assertEqual(sum(json.loads(levels).values()), level)
                if key.endswith("远程武器专家"):
                    self.assertEqual("Ranger" in json.loads(levels), level >= 6)

    def test_standalone_programs_and_labels(self):
        programs = {p.relative_to(ROOT).as_posix() for p in authored_files(ROOT)}
        self.assertTrue(
            {"strength/reviews/builds.py", "strength/reviews/index.py", "strength/resources/upstream.py"}
            <= programs
        )
        self.assertIn("data/strength/inputs/build-manuscripts/sources.json", selected_controls(ROOT))
        self.assertTrue(CONTROL_TASKS.is_file())
        prompts = controlled_prompts()
        self.assertEqual(set(prompts), set(AXES))
        self.assertEqual(sum(map(len, prompts.values())), 44)
        self.assertIn("译文申报", prompts[AXES[7]][3])

    def test_regional_seats_and_two_distinct_controls(self):
        actor = "Bard/Test/Book"
        plan = {
            "schema": 2,
            "shelves": [[actor, "same", 6, "Bard", "public", "arcavios", 0.125]],
            "regional_comparators": [[6, "arcavios", "Bard [已付款本职]"]],
            "calibration_sources": {actor: ["Bard [已付款本职]", "Bard"]},
        }
        seats = cold_regions.roster(plan)[6, "arcavios"]
        self.assertTrue({actor, "Bard", "Bard [已付款本职]", "Ref"} <= seats)

        def observed(work, key, level, env, team, mode, *, publisher):
            n = {
                (actor, "standard", False): 10,
                (actor, "arcavios", False): 18,
                ("Bard [已付款本职]", "standard", True): 7,
                ("Bard", "standard", False): 4,
            }[key, env, publisher]
            return {
                "field.1.0": {
                    "term_id": "field.1.0",
                    "evidence": {},
                    "raw_seat_pp": n,
                    "default_weight": 0.02,
                }
            }

        with patch("strength.function.rebuild.terms", observed):
            data = published_terms(None, actor, 6, "setting", plan=plan)["field.1.0.t2"]
            self.assertEqual(data["raw_seat_pp"], 8)
            self.assertEqual(data["contribution_pp"], 0.16)
        with self.assertRaises(ValueError):
            project({}, local_fraction=0.125)
        with self.assertRaises(ValueError):
            project({"x": {}}, paid_chassis={"x": {}})

    def test_empty_rule_directory_does_not_resolve_to_superproject(self):
        with TemporaryDirectory() as temp:
            with self.assertRaisesRegex(ValueError, "submodule"):
                check_sources(Path(temp))

    def test_historical_inventory_matches_the_committed_manifest(self):
        ledger = json.loads((ROOT / "docs/work-notes/source-rebuild/historical-inventory.json").read_bytes())
        manifest = PUBLIC / "releases" / ledger["edition"] / "release.json"
        self.assertEqual(checksum(manifest), ledger["manifest_sha256"])
        signed = json.loads(manifest.read_bytes())["files"]
        rows = ledger["records"]
        self.assertEqual(len({r["file"] for r in rows}), 26)
        for item in rows:
            official = signed[item["file"]]
            self.assertEqual((item["sha256"], item["bytes"]), (official["sha256"], official["bytes"]))
        for k in ("bytes", "compressed_bytes"):
            self.assertEqual(
                sum(r[k] for r in rows),
                ledger["accounting"]["host_history"][k if k == "bytes" else "compressed"],
            )

    def test_public_source_trace_needs_no_result_archive(self):
        folder = ROOT / "docs/work-notes/source-rebuild"
        proof = json.loads((folder / "verification.json").read_bytes())
        path = folder / "source-inputs.json.gz"
        self.assertEqual(checksum(path), proof["trace_sha256"])
        trace = json.loads(gzip.decompress(path.read_bytes()))
        self.assertEqual(len(trace["project"]), proof["project_inputs"])
        for name in trace["project"]:
            self.assertNotIn("..", Path(name).parts)
            self.assertFalse(
                name.startswith(
                    (
                        "tmp/",
                        "Rankings/",
                        "homebrews/",
                        "data/strength/local/",
                        "data/strength/releases/",
                        "data/strength/objects/",
                    )
                )
            )
            self.assertTrue((ROOT / name).is_file(), name)
        self.assertEqual(len(trace["upstream"]), proof["resource_inputs"]["licenced_rules"])
        self.assertTrue(all(k.partition("/")[0] in trace["source_revisions"] for k in trace["upstream"]))
        self.assertEqual(proof["regional"]["window_seats"], proof["cold_plan"]["regional_windows"])
        self.assertEqual(proof["regional"]["conflicting_duplicates"], 0)
        self.assertTrue(proof["trial"]["complete"])
