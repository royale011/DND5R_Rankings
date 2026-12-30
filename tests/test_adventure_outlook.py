"""Build and run together in a fresh external directory; no persistent cache."""
from pathlib import Path
import json
import subprocess
import tempfile
import unittest
from strength.adventure import outlook_edition, outlook_rules
from strength.adventure.live_pilot import ROOT, tree, sha


class OutlookCold(unittest.TestCase):
    def test_post_theft_ledge(self):
        with tempfile.TemporaryDirectory() as tmp:
            edition = outlook_edition.build(Path(tmp))
            manifest = (edition/'manifest.json').read_bytes()
            self.assertEqual(sha(manifest), edition.name)
            expected = {**json.loads(manifest), 'manifest.json':edition.name}
            self.assertEqual(tree(edition), expected)
            self.assertEqual(json.loads((edition/'adventure/outlook-rules.json').read_bytes()), outlook_rules.evidence())
            print('Outlook Cold:',edition.name,flush=True)
            subprocess.run(['node','--v8-pool-size=1','tests/adventure_outlook.mjs',str(edition)],cwd=ROOT,check=True,timeout=85)
            self.assertEqual(tree(edition), expected)
