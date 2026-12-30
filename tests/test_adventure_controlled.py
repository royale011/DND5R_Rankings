import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure import controlled_edition as edition, controlled_rules
from strength.adventure.live_pilot import ROOT, sha, tree


class Controlled(unittest.TestCase):
    def test_source_and_generated_drift_fail_closed(self):
        data = edition.inputs()
        expected = [f'T{t}.control.{i}.{j}' for t in range(1, 5) for i in range(11) for j in range(4)]
        self.assertEqual([x['key'] for x in data['tasks']], expected)
        self.assertTrue(all(len(r['sha256']) == 64 for r in data['rules'].values()))
        with self.assertRaisesRegex(ValueError, 'unreviewed controlled source'):
            edition.verified(edition.PROMPTS, b'changed', edition.PROJECT[edition.PROMPTS])
        with self.assertRaisesRegex(ValueError, 'unreviewed controlled Actor'):
            controlled_rules.transform(b'changed', b'', b'')

    def test_cold_real_controlled_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = edition.build(tmp)
            evidence = json.loads((out/'adventure/controlled.json').read_bytes())
            parent = Path(tmp)/evidence['parent']
            snapshots = {p: tree(p) for p in (parent, out)}
            for path, s in snapshots.items():
                self.assertEqual(s['manifest.json'], path.name)
                self.assertEqual(json.loads((path/'manifest.json').read_bytes()), {k:v for k,v in s.items() if k!='manifest.json'})
            self.assertEqual(evidence['generatedWardSha256'], edition.WARD)
            for rel, hashes in evidence['derived'].items():
                self.assertEqual(hashes, {'before': snapshots[parent][rel], 'after': snapshots[out][rel]})
            for path in out.rglob('function-engine.json'):
                for rel, digest in json.loads(path.read_bytes()).items():
                    self.assertEqual(digest, sha((path.parent/rel).read_bytes()))
            subprocess.run(['node', '--v8-pool-size=1', str(ROOT/'tests/adventure_controlled.mjs'), str(out)], check=True)
            self.assertEqual(snapshots, {p: tree(p) for p in snapshots})
