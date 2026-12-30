"""Exercise the handoff without downloading source submodules or a previous release."""

import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from strength.function.core import REF
from strength.reproduce import CHECKPOINT
from strength.reproduction.archive import AUTHORED
from strength.reproduction.catalog import restore
from strength.reproduction.checks import normalized
from strength.reproduction.compat import AFTER, BEFORE, SCHEDULER, legacy_model
from strength.reproduction.compile import author_sources
from strength.reproduction.fresh import collect
from strength.reproduction.observations import (
    FIELDS,
    checked_put,
    compact_plan,
    days,
    key,
    named_scene,
    read,
    verify_bundle,
)
from strength.reproduction.reader import Measurements
from strength.resources import Catalog
from strength.storage import read_only, write_json


class ReproductionTest(unittest.TestCase):
    def test_fixed_text_includes_approved_editorial_corrections(self):
        from strength.reproduction.checks import outputs
        from strength.storage import ROOT

        fixed = read(ROOT / "docs/work-notes/from-observations/expected.json")
        actual = outputs(ROOT)
        self.assertEqual(actual, {name: fixed[name] for name in actual})

    def test_archive_is_raw_and_complete(self):
        meta = verify_bundle(CHECKPOINT)
        self.assertEqual(len(meta["files"]), 44)
        self.assertEqual(meta["origin"], "retained physical observations")
        plan = read(CHECKPOINT / "scope.json")
        self.assertEqual(set(plan), {"calibration_sources", "shelves"})
        self.assertEqual(len(plan["shelves"]), 11540)
        wanted = {(l, z) for _, _, l, _, role, z, p in plan["shelves"] if p}
        peers = {(l, z) for l, z, _ in read(CHECKPOINT / "peers.gz")}
        self.assertEqual(len(wanted), 165)
        self.assertTrue(wanted <= peers)
        for lv in (1, 6, 13, 20):
            lanes = read(CHECKPOINT / f"damage-{lv:02}.gz")["Monk"]
            self.assertEqual([len(x) for x in lanes], [6] * 6)
            d, f, c = read(CHECKPOINT / f"function-{lv:02}.gz")[key(0, "Monk", "standard")]
            self.assertEqual((len(d), len(f), len(c[0])), (20, 46, 11))

    def test_missing_or_changed_observations_stop_before_scoring(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            doc = read(CHECKPOINT / "observations.json")
            first = next(iter(doc["files"]))
            (root / first).write_bytes(b"changed")
            write_json(root / "observations.json", doc)
            with self.assertRaisesRegex(ValueError, "Changed raw"):
                verify_bundle(root)
            doc["files"].pop(first)
            write_json(root / "observations.json", doc)
            with self.assertRaisesRegex(ValueError, "Incomplete"):
                verify_bundle(root)
            (root / "invalid.json").write_text("[NaN]", "utf8")
            with self.assertRaisesRegex(ValueError, "Non-finite"):
                read(root / "invalid.json")

    def test_registry_includes_the_actual_book_permissions_and_authors(self):
        with TemporaryDirectory() as tmp:
            root = restore(AUTHORED / "registry.json.gz", Path(tmp))
            with Catalog(root) as catalog:
                books = catalog.shelf("Monk", 1)
                self.assertTrue(any(x["category"] != "model" and x["native"] for x in books))
            author_sources(root)
            with closing(read_only(root / "review-index.sqlite3")) as db:
                self.assertEqual(db.execute("select count(*) from document").fetchone()[0], 574)
                self.assertFalse(
                    db.execute(
                        "select 1 from section where section_kind in ('historical_strength','historical_measurement','navigation','design')"
                    ).fetchone()
                )
                self.assertEqual(db.execute("select count(*) from build").fetchone()[0], 15)

    def test_paired_jobs_reject_mismatched_replacements(self):
        bank = {}
        checked_put(bank, "reference", [[0.7], [], []])
        checked_put(bank, "reference", [[0.7 + 1e-15], [0.6], []])
        self.assertEqual(bank["reference"], [[0.7], [0.6], []])
        with self.assertRaisesRegex(ValueError, "Mismatched role"):
            checked_put(bank, "reference", [[0.71], [], []])
        m = Measurements.__new__(Measurements)
        m.func = {2: read(CHECKPOINT / "function-02.gz")}
        data = m._data(0, "Monk", 2, "standard", 2)[0]
        self.assertEqual(set(data), set(days(2)))
        m.func[2][key(0, REF, "standard")][0][0][0] += 0.01
        with self.assertRaisesRegex(ValueError, "Different replacement"):
            m._data(0, "Monk", 2, "standard", 2)

    def test_named_scene_uses_both_teams_branches_and_replicates(self):
        def row(rep):
            return {"candidate": {"mean": [0.1 * rep, 0, 0, 0.2, 0.3, 0.4]}}

        raw = [["day", i, j, r, row(r)] for i, j, r in days(6)]
        raw.extend(["field", i, b, h, r, row(r)] for i, b, h in FIELDS for r in (0, 1))
        d, f, c = named_scene({"absolute": raw}, 6, "candidate")
        self.assertEqual((len(d), len(f), c), (20, 46, []))
        self.assertEqual(d[1], [0.1, 0.2, 0.3, 0.4])
        self.assertEqual(f, [[0.0, 0.1]] * 46)
        with self.assertRaises(KeyError):
            named_scene({"absolute": raw[:-1]}, 6, "candidate")

    def test_trial_does_not_establish_a_full_population(self):
        with TemporaryDirectory() as tmp:
            work = Path(tmp)
            write_json(work / "source-plan.json", {"trial": True})
            with self.assertRaisesRegex(ValueError, "sample"):
                collect(work, work / "resources", work / "out", 1)
            self.assertFalse((work / "out").exists())

    def test_only_the_exact_scheduler_change_can_reuse_a_legacy_plan(self):
        source = {"authored": {SCHEDULER: AFTER, "other": "untouched"}}
        self.assertEqual(legacy_model(source)["authored"], {SCHEDULER: BEFORE, "other": "untouched"})
        self.assertEqual(source["authored"][SCHEDULER], AFTER)
        source["authored"][SCHEDULER] = "unknown"
        self.assertIs(legacy_model(source), source)
        plan = {
            "shelves": [["Example", "same", 2, "Bard", "controls", "standard", 0]],
            "calibration_sources": {"Example": ["Bard", "Bard"]},
        }
        with self.assertRaises(ValueError):
            compact_plan(plan)
        plan["legacy_labels"] = True
        self.assertEqual(compact_plan(plan)["shelves"][0][4], "public")
        plan["calibration_sources"] = {}
        with self.assertRaises(ValueError):
            compact_plan(plan)

    def test_comparison_preserves_changes_to_content(self):
        with TemporaryDirectory() as tmp:
            f = Path(tmp) / "note.md"
            f.write_text("<!-- strength_edition: reproduced-abcd -->\n14.738\n", "utf8")
            before = normalized(f)
            f.write_text("<!-- strength_edition: v2.41.4-strength-aaaa -->\n14.738\n", "utf8")
            self.assertEqual(before, normalized(f))
            f.write_text("<!-- strength_edition: reproduced-abcd -->\n14.739\n", "utf8")
            self.assertNotEqual(before, normalized(f))

    def test_discovery_only_preserves_reviewed_forward_edges(self):
        from strength.reproduction.compat import (
            CHECKLIST, DISPLAY_ONLY, PRE_DISCOVERY, INTERMEDIATE, matching_dependency,
        )
        old, current = DISPLAY_ONLY[CHECKLIST]
        for source in (old, INTERMEDIATE, PRE_DISCOVERY):
            self.assertTrue(matching_dependency(CHECKLIST, source, current))
            self.assertFalse(matching_dependency(CHECKLIST, current, source))
            self.assertFalse(matching_dependency("another.py", source, current))
            self.assertFalse(matching_dependency(CHECKLIST, source, "unreviewed"))
        for source in (old, INTERMEDIATE):
            self.assertTrue(matching_dependency(CHECKLIST, source, PRE_DISCOVERY))
        self.assertFalse(matching_dependency(CHECKLIST, old, INTERMEDIATE))

    def test_grade_only_changes_keep_exact_source_jobs_reusable(self):
        from strength.reproduction.compat import DISPLAY_ONLY, matching_inputs, matching_dependency
        from strength.storage import ROOT, checksum

        previous = {"code": {k: v[0] for k, v in DISPLAY_ONLY.items()}, "survey": "same"}
        live = {"code": {k: checksum(ROOT / k) for k in DISPLAY_ONLY}, "survey": "same"}
        self.assertTrue(matching_inputs(previous, live))
        self.assertFalse(matching_inputs(previous, {**live, "survey": "different"}))
        self.assertFalse(matching_inputs(previous, {**live, "code": {}}))
        for name, (old, new) in DISPLAY_ONLY.items():
            self.assertTrue(matching_dependency(name, old, new))
            self.assertFalse(matching_dependency("another.py", old, new))
            self.assertFalse(matching_dependency(name, old, "unreviewed"))
            self.assertFalse(matching_dependency(name, new, old))
