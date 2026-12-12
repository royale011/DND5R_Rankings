"""Cold chapter 11: build, use the public CLI, and exercise native negatives."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from strength.adventure.live_pilot import ROOT, sha, tree


class DismantleCold(unittest.TestCase):
    def test_chapter_11_episode(self):
        with tempfile.TemporaryDirectory() as tmp:
            build = [sys.executable, '-B', '-m', 'strength.adventure.dismantle_edition', '--work', tmp]
            child = Path(subprocess.check_output(build, cwd=ROOT, text=True, timeout=80).strip())
            origin = json.loads((child/'adventure/dismantle-origin.json').read_bytes())
            parent = Path(tmp)/origin['parent']

            def immutable(edition):
                raw = (edition/'manifest.json').read_bytes()
                self.assertEqual(sha(raw), edition.name)
                self.assertEqual(tree(edition), {**json.loads(raw), 'manifest.json': edition.name})

            immutable(parent)
            immutable(child)
            self.assertEqual((parent/'adventure/party_source.mjs').read_bytes(),
                             (ROOT/'strength/adventure/party_source.mjs').read_bytes())
            self.assertEqual((child/'adventure/session_core.mjs').read_bytes(),
                             (parent/'adventure/session_core.mjs').read_bytes())
            node = ['node', '--v8-pool-size=1']
            subprocess.run([*node, 'tests/adventure_dismantle.mjs', str(child)], cwd=ROOT, check=True, timeout=85)
            report = json.loads(subprocess.check_output([*build, '--run'], cwd=ROOT, timeout=85))
            self.assertEqual(report['entry']['tableMode'], 'blind')
            self.assertTrue(report['won'])
            self.assertEqual(report['contract']['value'], 1)
            self.assertFalse(report['rankEligible'])
            immutable(parent)
            immutable(child)
