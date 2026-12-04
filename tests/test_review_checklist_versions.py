from __future__ import annotations

import unittest
import json
import tempfile
from pathlib import Path
from unittest.mock import patch

from tools import rebuild_official_review_checklist as checklist_module

from tools.rebuild_official_review_checklist import (
    ARTIFICER_EFA_ROWS,
    Row,
    cleanup_rows,
    category_for_source,
    source_era,
    merge_existing_external_state,
    parse_build_rows,
    parse_rows,
)


def review_table(checkbox: str, version: str | None) -> str:
    if version is None:
        return (
            "| Checkbox | Class / Subclass name (EN) | CN name counterpart | Resource abbr. name | 备注 |\n"
            "|---|---|---|---|---|\n"
            f"| {checkbox} | Fighter | 战士 | XPHB | note |\n"
        )
    return (
        "| Checkbox | Scale version | Class / Subclass name (EN) | CN name counterpart | Resource abbr. name | 备注 |\n"
        "|---|---|---|---|---|---|\n"
        f"| {checkbox} | {version} | Fighter | 战士 | XPHB | note |\n"
    )


def build_table(checkbox: str, version: str | None) -> str:
    if version is None:
        return (
            "| Checkbox | Build file | Primary chassis | 备注 |\n"
            "|---|---|---|---|\n"
            f"| {checkbox} | build.md | Fighter | note |\n"
        )
    return (
        "| Checkbox | Scale version | Build file | Primary chassis | 备注 |\n"
        "|---|---|---|---|---|\n"
        f"| {checkbox} | {version} | build.md | Fighter | note |\n"
    )


class ChecklistVersionTests(unittest.TestCase):
    def test_retired_scag_and_tce_rows_do_not_remove_the_new_editions(self):
        rows=[Row('- [ ]',n,n,s) for n,s in [('Wizard - Bladesinging','TCE'),('Wizard - Bladesinger','FRHoF'),
              ('Fighter - Purple Dragon Knight (Banneret)','SCAG'),('Fighter - Banneret','FRHoF')]]
        current,_=cleanup_rows(rows,{})
        pairs={(r.name_en,r.source) for r in current}
        self.assertIn(('Wizard - Bladesinger','FRHoF'),pairs)
        self.assertIn(('Fighter - Banneret','FRHoF'),pairs)
        self.assertNotIn(('Wizard - Bladesinging','TCE'),pairs)
        self.assertNotIn(('Fighter - Purple Dragon Knight (Banneret)','SCAG'),pairs)

    def test_wow_reprints_use_the_new_official_identity(self) -> None:
        new = Row("- [ ]", "Monk - Warrior of Mystic Brews", "秘酿武者", "WoW")
        ua = Row("- [x]", "Monk - Warrior of Intoxication", "醉拳僧", "XUA2025SubclassesUpdate", "", "overall-v1.0")
        old = Row("- [ ]", "Monk - Way of the Drunken Master", "醉拳宗", "XGE")
        rows, _ = cleanup_rows([ua, new], {})
        self.assertEqual(category_for_source("WoW"), "official")
        self.assertEqual(source_era("WoW"), "2024")
        self.assertEqual(checklist_module.canonical_name(old), checklist_module.canonical_name(new))
        self.assertIn(new, rows)
        self.assertNotIn(ua, rows)

    def test_same_named_official_domain_preserves_partner_theurgy_state(self) -> None:
        domain = Row("- [ ]", "Cleric - Shadow Domain", "暗影领域", "BookOfEbonTides")
        official = Row("- [ ]", domain.name_en, "Shadow Domain", "WoW")
        name = "Wizard - Theurgy - Shadow Domain"
        partner = Row("- [x]", name, "神圣奇术", "UAWarlockAndWizard + BookOfEbonTides", "review", "overall-v1.0")
        other = Row("- [ ]", name, "神圣奇术", "UAWarlockAndWizard + WoW")
        rows, _ = cleanup_rows([domain, official, partner, other], {})
        self.assertIn(partner, rows)
        self.assertIn(other, rows)

    def test_external_discovery_keeps_renamed_official_school_excluded(self) -> None:
        published = Row("- [ ]", "Wizard - Conjurer", "咒法师", "AU")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            subclasses = root / "5etools-homebrew" / "subclass"
            subclasses.mkdir(parents=True)
            (subclasses / "Example; School Rewrite.json").write_text(json.dumps({
                "subclass": [{"name": "School of Conjuration", "className": "Wizard", "source": "Example"}]
            }), encoding="utf-8")
            with patch.multiple(checklist_module, ROOT=root, DISCOVER_EXTERNAL_HOMEBREW_DIRS=[subclasses]):
                self.assertEqual(checklist_module.discover_external_homebrew_rows([published]), [])

    def test_verified_partner_class_does_not_promote_other_magus_sources(self) -> None:
        current = Row("- [ ]", "Magus", "魔战士", "魔战士2024")
        subclass = Row("- [ ]", "Magus - Heaven’s Guard", "魔战士 - 天穹守望", "魔战士2024")
        raw = Row("- [ ]", "Magus", "Magus", "LLMC")
        legacy = Row("- [ ]", "Magus", "Magus", "BHMagus")
        rows, _ = cleanup_rows([current, subclass, raw, legacy], {})
        self.assertIn(current, rows)
        self.assertIn(subclass, rows)
        self.assertNotIn(raw, rows)
        self.assertNotIn(legacy, rows)
        self.assertEqual(category_for_source(current.source), "partner")
        self.assertEqual(source_era(current.source), "2024")

    def test_au_publication_supersedes_same_era_ua_without_transferring_state(self) -> None:
        old = Row("- [x]", "Fighter - Arcane Archer (UA)", "魔射手", "XUA2025ArcaneUpdates", "old review", "overall-v1.0")
        new = Row("- [ ]", "Fighter - Arcane Archer", "魔射手", "AU")
        rows, audit = cleanup_rows([old, new], {"AU": "2026-09-15"})
        self.assertEqual(category_for_source("AU"), "official")
        self.assertEqual(source_era("AU"), "2024")
        self.assertIn(new, rows)
        self.assertNotIn(old, rows)
        self.assertTrue(any("Fighter/Arcane Archer/AU" in item for item in audit))

    def test_published_wizard_successor_does_not_recreate_legacy_todo(self) -> None:
        new = Row("- [ ]", "Wizard - Conjurer", "法师 - 咒法师", "AU")
        rows, _ = cleanup_rows([new], {"AU": "2026-09-15"})
        self.assertIn(new, rows)
        self.assertFalse(any(row.name_en == "Wizard - School of Conjuration" for row in rows))
        self.assertFalse(any(row.name_en == "Wizard - School of Enchantment" for row in rows))

    def test_underdark_ua_retains_the_legacy_official_spores_option(self) -> None:
        old = Row("- [x]", "Druid - Circle of Spores", "孢子结社", "TCE", "legacy review", "overall-v1.0")
        new = Row("- [ ]", "Druid - Circle of Spores", "孢子结社", "XUA2026UnderdarkOptions2")
        rows, _ = cleanup_rows([old, new], {"TCE": "2020-11-17", "XUA2026UnderdarkOptions2": "2026-09-10"})
        self.assertIn(old, rows)
        self.assertIn(new, rows)

    def test_legacy_tables_are_the_only_inference_path(self) -> None:
        self.assertEqual(parse_rows(review_table("- [x]", None))[0].scale_version, "overall-v1.0")
        self.assertEqual(parse_rows(review_table("- [ ]", None))[0].scale_version, "unreviewed")
        self.assertEqual(parse_build_rows(build_table("- [x]", None))[0].scale_version, "overall-v1.0")

    def test_new_tables_require_valid_state_pairs(self) -> None:
        self.assertEqual(
            parse_rows(review_table("- [x]", "overall-v2.0"))[0].scale_version,
            "overall-v2.0",
        )
        invalid = (
            ("- [x]", ""),
            ("- [x]", "banana-v9"),
            ("- [x]", "unreviewed"),
            ("- [ ]", "overall-v2.0"),
        )
        for checkbox, version in invalid:
            with self.subTest(checkbox=checkbox, version=version):
                with self.assertRaises(ValueError):
                    parse_rows(review_table(checkbox, version))
                with self.assertRaises(ValueError):
                    parse_build_rows(build_table(checkbox, version))

    def test_efa_cleanup_preserves_completed_state_and_note(self) -> None:
        completed = Row(
            "- [x]",
            "Artificer",
            "奇械师",
            "EFA",
            "completed note",
            "overall-v2.0",
        )
        rows, _ = cleanup_rows([completed], {})
        found = next(row for row in rows if row.name_en == "Artificer")
        self.assertEqual(found, completed)
        self.assertEqual(
            sum(row.source == "EFA" for row in rows), len(ARTIFICER_EFA_ROWS)
        )

    def test_conflicting_duplicate_fails_closed(self) -> None:
        first = Row("- [ ]", "Fighter", "战士", "XPHB")
        second = Row(
            "- [x]", "Fighter", "战士", "XPHB", "done", "overall-v2.0"
        )
        with self.assertRaisesRegex(ValueError, "conflicting duplicate"):
            cleanup_rows([first, second], {})

    def test_identical_duplicate_is_safe_to_deduplicate(self) -> None:
        row = Row("- [ ]", "Fighter", "战士", "XPHB")
        rows, audit = cleanup_rows([row, row], {})
        self.assertEqual(sum(item.name_en == "Fighter" for item in rows), 1)
        self.assertTrue(any("removed exact duplicate" in item for item in audit))

    def test_external_state_merge_rejects_conflicting_duplicate(self) -> None:
        discovered = Row("- [ ]", "Fighter", "战士", "XPHB")
        completed = Row(
            "- [x]", "Fighter", "战士", "XPHB", "done", "overall-v2.0"
        )
        unopened = Row("- [ ]", "Fighter", "战士", "XPHB")
        with self.assertRaisesRegex(
            ValueError, "conflicting duplicate external checklist"
        ):
            merge_existing_external_state(
                [discovered], [completed, unopened]
            )


if __name__ == "__main__":
    unittest.main()
