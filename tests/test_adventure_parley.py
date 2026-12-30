"""在全新的外部目录核对原文、父版本和实际 Node 入口。"""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from strength.adventure import parley_edition, parley_rules
from strength.adventure.live_pilot import ROOT, HERE, sha, tree


class ParleyCold(unittest.TestCase):
    def test_negotiation_and_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            edition = parley_edition.build(tmp)
            manifest = (edition/'manifest.json').read_bytes()
            self.assertEqual(sha(manifest), edition.name)
            expected = {**json.loads(manifest), 'manifest.json': edition.name}
            adv = edition/'adventure'
            self.assertEqual(json.loads((adv/'parley-rules.json').read_bytes()), parley_rules.evidence())
            origin = json.loads((adv/'parley-origin.json').read_bytes())
            parent = Path(tmp)/origin['parent']
            parent_files = tree(parent)
            self.assertFalse((parent/'adventure/parley.mjs').exists())
            for f in parley_edition.MODULES:
                self.assertEqual((adv/f).read_bytes(), (HERE/f).read_bytes())
            self.assertEqual(tree(edition), expected)
            subprocess.run(['node', '--v8-pool-size=1', 'tests/adventure_parley.mjs', str(edition)],
                           cwd=ROOT, check=True, timeout=120)
            self.assertEqual(tree(parent), parent_files)
            self.assertEqual(tree(edition), expected)


if __name__ == '__main__':
    unittest.main()
