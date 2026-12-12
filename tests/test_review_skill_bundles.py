from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from tools.build_review_skill_bundles import CORE, OFFICIAL, PROFILES, ROOT, SKILLS, build, rebase_links


class ReviewSkillBundlesTests(unittest.TestCase):
    def test_adventure_guidance_matches_the_reviewed_combat_policy(self) -> None:
        # Updating a reference can leave all four bundles consistent but break
        # every native battle that authenticates this text before building.
        from strength.adventure import combat_horizon

        path = ROOT / combat_horizon.POLICY
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), combat_horizon.POLICY_SHA256)

    def copy_skills(self, root: Path) -> None:
        for profile in PROFILES:
            shutil.copytree(ROOT / SKILLS / profile, root / SKILLS / profile)

    def test_checked_in_outputs_match_current_sources_and_hashes(self) -> None:
        artifacts = build()
        for path, text in artifacts.items():
            with self.subTest(path=path):
                self.assertEqual((ROOT / path).read_text(encoding="utf-8"), text)
        manifest = json.loads(artifacts[Path("docs/skill-bundles/manifest.json")])
        for record in manifest["bundles"]:
            output = artifacts[Path(record["path"])].encode()
            self.assertEqual(record["bytes"], len(output))
            self.assertEqual(record["sha256"], hashlib.sha256(output).hexdigest())

    def test_common_constraint_edit_updates_every_entry_and_bundle(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.copy_skills(root)
            before = build(root)
            with (root / CORE).open("a", encoding="utf-8") as stream:
                stream.write("\n新的共同约束，用于验证传播。\n")
            after = build(root)
            for profile in PROFILES:
                entry = SKILLS / profile / "SKILL.md"
                output = Path("docs/skill-bundles") / f"{profile}.md"
                self.assertNotEqual(before[entry], after[entry])
                self.assertNotEqual(before[output], after[output])
            # Rendering is pure: check mode can safely compare without rewriting.
            self.assertEqual((root / SKILLS / OFFICIAL / "SKILL.md").read_text(), before[SKILLS / OFFICIAL / "SKILL.md"])

    def test_missing_or_unbundled_normative_reference_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.copy_skills(root)
            reference = root / SKILLS / OFFICIAL / "references/source-evidence.md"
            with reference.open("a", encoding="utf-8") as stream:
                stream.write("\n[新增规范](nested/new.md)\n")
            with self.assertRaisesRegex(ValueError, "missing skill reference"):
                build(root)
            target = reference.parent / "nested/new.md"
            target.parent.mkdir()
            target.write_text("# 新规范\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unbundled skill reference"):
                build(root)

    def test_new_core_link_checked_before_writing_generated_entries(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.copy_skills(root)
            core = root / CORE
            original = core.read_text(encoding="utf-8")
            core.write_text(original + "\n[新条款](missing-rule.md)\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "missing skill reference"):
                build(root)
            self.assertFalse((root / "docs/skill-bundles").exists())

    def test_directory_uses_live_headings_and_keeps_source_anchors(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.copy_skills(root)
            topic = SKILLS / OFFICIAL / "references/source-evidence.md"
            ref = root / topic
            _, body = ref.read_text(encoding="utf-8").split("\n", 1)
            ref.write_text("# 证据核对试例\n" + body, encoding="utf-8")
            outputs = build(root)
            for profile in PROFILES:
                text = outputs[Path("docs/skill-bundles") / f"{profile}.md"]
                with self.subTest(profile=profile):
                    line = next(s for s in text.splitlines() if s.startswith("- [证据核对试例]"))
                    self.assertIn(topic.as_posix(), line)
                    anchor = line.split("(#", 1)[1].split(")", 1)[0]
                    section = text.split(f'<a id="{anchor}"></a>', 1)[1].split('<a id="source-', 1)[0]
                    self.assertIn(topic.as_posix(), section)
                    self.assertIn("# 证据核对试例", section)

    def test_private_and_historical_content_is_not_swept_into_bundle(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.copy_skills(root)
            marker = "PRIVATE-OR-OBSOLETE-CONTENT"
            for relative in ["homebrews/secret.md", "docs/work-notes/history/old.md",
                             f"{SKILLS}/{OFFICIAL}/references/archive/old.md"]:
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(marker, encoding="utf-8")
            artifacts = build(root)
            self.assertTrue(all(marker not in text for text in artifacts.values()))
            manifest = json.loads(artifacts[Path("docs/skill-bundles/manifest.json")])
            homebrew = next(x for x in manifest["bundles"] if x["profile"] == PROFILES[1])
            self.assertNotIn(f"{SKILLS}/{OFFICIAL}/SKILL.md", [x["path"] for x in homebrew["inputs"]])

    def test_links_retain_source_target_and_code_is_unchanged(self) -> None:
        source = Path(".codex/skills/sample/references/topic.md")
        target = Path("docs/skill-bundles/sample.md")
        text = "[本节](#section) [其他](other.md#part) [网页](https://example.org/a)\n```md\n[x](raw.md)\n```\n"
        result = rebase_links(text, source, target)
        self.assertIn("../../.codex/skills/sample/references/topic.md#section", result)
        self.assertIn("../../.codex/skills/sample/references/other.md#part", result)
        self.assertIn("[网页](https://example.org/a)", result)
        self.assertIn("```md\n[x](raw.md)\n```", result)

    def test_reference_cannot_copy_private_content_through_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.copy_skills(root)
            private = root / "homebrews/secret.md"
            private.parent.mkdir()
            private.write_text("private source", encoding="utf-8")
            link = root / SKILLS / OFFICIAL / "references/redirect.md"
            try:
                link.symlink_to(private)
            except OSError:
                self.skipTest("symlink creation unavailable")
            with self.assertRaisesRegex(ValueError, "symlinks"):
                build(root)

    def test_check_cli_detects_stale_reference_without_writing(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.copy_skills(root)
            script = root / "tools/build_review_skill_bundles.py"
            script.parent.mkdir()
            shutil.copyfile(ROOT / "tools/build_review_skill_bundles.py", script)
            generated = subprocess.run([sys.executable, str(script)], capture_output=True, text=True)
            self.assertEqual(generated.returncode, 0, generated.stderr)
            reference = root / SKILLS / OFFICIAL / "references/source-evidence.md"
            with reference.open("a", encoding="utf-8") as stream:
                stream.write("\n新来源条件。\n")
            outputs = list((root / "docs/skill-bundles").iterdir())
            before = {p: p.read_bytes() for p in outputs}
            checked = subprocess.run([sys.executable, str(script), "--check"], capture_output=True, text=True)
            self.assertEqual(checked.returncode, 1)
            self.assertEqual(before, {p: p.read_bytes() for p in outputs})


if __name__ == "__main__":
    unittest.main()
