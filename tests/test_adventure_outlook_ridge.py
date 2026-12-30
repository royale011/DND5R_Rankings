"""Run both real edition entries from one fresh external workspace."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure import outlook_ridge_edition, outlook_ridge_rules
from strength.adventure.live_pilot import ROOT, sha, tree


class OutlookRidgeCold(unittest.TestCase):
    def test_continuous_pursuit(self):
        with tempfile.TemporaryDirectory() as tmp:
            child = outlook_ridge_edition.build(Path(tmp))
            adv = child / 'adventure'
            parent = Path(tmp) / json.loads((adv / 'outlook-ridge-origin.json').read_bytes())['parent']
            saved = {}
            for edition in (parent, child):
                manifest = (edition / 'manifest.json').read_bytes()
                self.assertEqual(edition.name, sha(manifest))
                saved[edition] = {**json.loads(manifest), 'manifest.json': edition.name}
                self.assertEqual(tree(edition), saved[edition])
            self.assertEqual((parent / 'adventure/outlook.mjs').read_bytes(), (adv / 'outlook.mjs').read_bytes())
            self.assertFalse((parent / 'adventure/outlook-ridge-rules.json').exists())
            self.assertEqual(json.loads((adv / 'outlook-ridge-rules.json').read_bytes()), outlook_ridge_rules.evidence())
            for name, edition in [('outlook', parent), ('outlook_ridge', child)]:
                subprocess.run(['node', '--v8-pool-size=1', f'tests/adventure_{name}.mjs', str(edition)],
                               cwd=ROOT, check=True, timeout=85)
            for edition, expected in saved.items():
                self.assertEqual(tree(edition), expected)
