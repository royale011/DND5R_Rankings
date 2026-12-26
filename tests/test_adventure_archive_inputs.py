"""Fast local preflight for two historical file lists. Keep the full replay tests."""

import json
import unittest
from hashlib import sha256

from strength.storage import ROOT


class HistoricalInputs(unittest.TestCase):
    def test_frozen_families(self):
        source = ROOT / "strength/adventure"
        notes = ROOT / "docs/work-notes"
        for pattern, suffixes, path, key in (
            ("fork_*", (".py", ".inc", ".mjs"), "fork-20261222/evidence.json", "basis"),
            ("choice_*", (".py",), "choices-20261219/audit.json", "code"),
        ):
            with self.subTest(archive=path):
                locked = json.loads((notes / path).read_bytes())[key]
                # Mirror each historical discovery rule, before loading a costly run.
                actual = {
                    p.name: p for p in source.glob(pattern) if p.suffix in suffixes
                }
                expected = {
                    name
                    for name in locked
                    if name.startswith(pattern[:-1]) and name.endswith(suffixes)
                }
                self.assertEqual(set(actual), expected, f"{pattern} is part of {path}")
                for name, entry in actual.items():
                    self.assertEqual(
                        sha256(entry.read_bytes()).hexdigest(), locked[name], name
                    )
