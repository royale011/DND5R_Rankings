import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from strength.adventure import allies_edition as edition
from strength.adventure.live_pilot import HERE, ROOT, tree, sha


class AlliesTransit(unittest.TestCase):
    def test_cold_episode(self):
        files = [HERE/f for f in edition.SHARED] + [ROOT/'5etools-src/data'/f for f, _, _ in edition.PINS.values()]
        files += [Path(__file__), ROOT/'tests/adventure_allies.mjs']
        before = {p: sha(p.read_bytes()) for p in files}
        with tempfile.TemporaryDirectory() as tmp:
            out = edition.build(tmp)
            rules = json.loads((out/'adventure/allies.json').read_bytes())
            base = Path(tmp)/rules['base']
            snapshots = {p: tree(p) for p in (out, base)}
            for p, snapshot in snapshots.items():
                self.assertEqual(snapshot['manifest.json'], p.name)
                self.assertEqual(json.loads((p/'manifest.json').read_bytes()), {k:v for k,v in snapshot.items() if k!='manifest.json'})
            self.assertEqual(rules['picks'], edition.PICKS)
            for target, row in rules['derived'].items():
                self.assertEqual(row['before'], snapshots[base][row['source']])
                self.assertEqual(row['after'], snapshots[out][target])
            packet = json.loads((out/'packet.json').read_bytes())
            self.assertEqual(rules['turns']['actor']['path'], packet['nativePath'])
            self.assertEqual(rules['turns']['actor']['sha256'], snapshots[out][packet['nativePath']])
            # Original runtime/cache including every member of the inner Cold
            # manifest is preserved, not just an unchanged manifest file.
            for name, h in snapshots[base].items():
                if name.startswith('runtime/'):
                    self.assertEqual(snapshots[out][name], h)
            for p in base.rglob('function-engine.json'):
                for name, h in json.loads(p.read_bytes()).items():
                    self.assertEqual(sha((out/p.parent.relative_to(base)/name).read_bytes()), h)
            subprocess.run(['node', '--test-concurrency=1', str(ROOT/'tests/adventure_allies.mjs'), str(out)], check=True)
            self.assertEqual(snapshots, {p: tree(p) for p in snapshots})
            print('cold base:', base.name, 'episode:', out.name, flush=True)
        self.assertEqual(before, {p: sha(p.read_bytes()) for p in files})
