"""Cold entry point: build beside the parent and execute the real JS scene."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from strength.adventure import avernus_edition, avernus_rules
from strength.adventure.live_pilot import ROOT, sha, tree


class AvernusCold(unittest.TestCase):
    def test_scene(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            edition = avernus_edition.build(work)
            manifest = (edition / 'manifest.json').read_bytes()
            self.assertEqual(sha(manifest), edition.name)
            expected = {**json.loads(manifest), 'manifest.json': edition.name}
            self.assertEqual(tree(edition), expected)
            parent = work / json.loads((edition / 'adventure/avernus-origin.json').read_bytes())['parent']
            before = tree(parent)
            self.assertNotIn('adventure/avernus.mjs', before)
            for name in ('adventure/native.mjs', 'adventure/party_source.mjs',
                         'adventure/session_core.mjs', 'adventure/native_payments.mjs'):
                self.assertEqual(before[name], expected[name])
            self.assertEqual(json.loads((edition / 'adventure/avernus-rules.json').read_bytes()), avernus_rules.evidence())
            subprocess.run(['node', '--v8-pool-size=1', 'tests/adventure_avernus.mjs', str(edition)],
                           cwd=ROOT, check=True, timeout=75)
            self.assertEqual(tree(edition), expected)
            self.assertEqual(tree(parent), before)

    def test_reject_changed_source_pins(self):
        # Only the test's scratch copy of the pins changes, never a source file.
        pins = json.loads((avernus_rules.HERE / 'avernus_sources.json').read_bytes())
        with tempfile.TemporaryDirectory() as tmp, patch.object(avernus_rules, 'HERE', Path(tmp)):
            target = Path(tmp) / 'avernus_sources.json'
            original = pins[0]['sha256']
            pins[0]['sha256'] = '0' * 64
            target.write_text(json.dumps(pins), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'changed source document'):
                avernus_rules.evidence()
            pins[0]['sha256'] = original
            pins[0]['rows'][0][1] = '/3'
            target.write_text(json.dumps(pins), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'changed/duplicate source object'):
                avernus_rules.evidence()
