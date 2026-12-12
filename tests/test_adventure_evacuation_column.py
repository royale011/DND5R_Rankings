"""Cold build, addressed ancestors, real Node replay, and deliberate negatives."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure import evacuation_column_edition, evacuation_t5_edition
from strength.adventure.live_pilot import ROOT, tree


class EvacuationColumn(unittest.TestCase):
    def test_cold(self):
        with tempfile.TemporaryDirectory() as work:
            parent = evacuation_t5_edition.build(work)
            base = Path(work)/json.loads((parent/'t5.json').read_bytes())['base']
            before = {p: tree(p) for p in (parent, base)}
            child = evacuation_column_edition.build(work)
            self.assertEqual(json.loads((child/'column.json').read_bytes())['parent'], parent.name)
            before[child] = tree(child)
            for p, files in before.items():
                self.assertEqual(files['manifest.json'], p.name)
                self.assertEqual(json.loads((p/'manifest.json').read_bytes()),
                                 {k: v for k, v in files.items() if k != 'manifest.json'})
            subprocess.run(['node', '--v8-pool-size=1', '--test-concurrency=1',
                            str(ROOT/'tests/adventure_evacuation_column.mjs'), str(child)],
                           check=True, cwd=ROOT, timeout=180)
            self.assertEqual(before, {p: tree(p) for p in before})
            print('4C column cold child:', child.name, 'T5 parent:', parent.name, flush=True)


if __name__ == '__main__':
    unittest.main()
