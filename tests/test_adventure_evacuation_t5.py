"""Cold public-source build and Node replay. No fixtures or api-evidence import."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure import evacuation_t5_edition as edition
from strength.adventure.live_pilot import ROOT, tree


class EvacuationT5(unittest.TestCase):
    def test_cold(self):
        with tempfile.TemporaryDirectory() as work:
            task = edition.build(work)
            packet = json.loads((task/'t5.json').read_bytes())
            base = Path(work)/packet['base']
            before = {p: tree(p) for p in (task, base)}
            for p, files in before.items():
                self.assertEqual(files['manifest.json'], p.name)
                self.assertEqual(json.loads((p/'manifest.json').read_bytes()),
                                 {k:v for k,v in files.items() if k != 'manifest.json'})
            self.assertEqual(packet['picks'], edition.PICKS)
            self.assertEqual(packet['turns']['parent'], base.name)
            run = ['node', '--test-concurrency=1', str(ROOT/'tests/adventure_evacuation_t5.mjs'), str(task)]
            subprocess.run(run, check=True, cwd=ROOT)
            self.assertEqual(before, {p: tree(p) for p in before})
            print('T5 cold base:', base.name, 'episode:', task.name, flush=True)


if __name__ == '__main__':
    unittest.main()
