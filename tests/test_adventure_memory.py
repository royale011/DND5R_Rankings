"""Real native spell/rest ledger with the source-qualified memory episode."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from strength.adventure import memory_edition
from strength.adventure.live_pilot import ROOT, sha, tree


class SourceMemory(unittest.TestCase):
    def test_source_fog_remedy_routes_and_testimony_delivery(self):
        with tempfile.TemporaryDirectory() as work:
            out = memory_edition.build(work)
            body = json.loads((out/'memory.json').read_bytes())
            self.assertEqual(body['rules']['Divine Intervention']['row']['level'], 10)
            self.assertEqual(body['producer'], sha(Path(memory_edition.__file__).read_bytes()))
            parent = out.parent/body['native']
            frozen = tree(parent)
            self.assertEqual(sha((parent/'manifest.json').read_bytes()), parent.name)
            for name, (path, pointer, digest) in memory_edition.PINS.items():
                proof = body['rules'][name]
                self.assertEqual(proof['rowSha256'], digest)
                self.assertEqual((proof['ref']['path'],proof['ref']['pointer']), (path,pointer))
            subprocess.run(['node','tests/adventure_memory.mjs',str(out)],cwd=ROOT,check=True,timeout=60)
            self.assertEqual(tree(parent), frozen)
