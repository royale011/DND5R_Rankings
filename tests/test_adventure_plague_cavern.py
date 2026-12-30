"""Build a separate verified Cold and run the actual Node entry."""
import json
import subprocess
import tempfile
import unittest

from strength.adventure import plague_cavern_edition, plague_cavern_rules
from strength.adventure.live_pilot import ROOT, sha, tree


class CavernCold(unittest.TestCase):
    def test_cavern_child(self):
        with tempfile.TemporaryDirectory() as tmp:
            child = plague_cavern_edition.build(tmp)
            manifest = (child / 'manifest.json').read_bytes()
            self.assertEqual(sha(manifest), child.name)
            before = {**json.loads(manifest), 'manifest.json': child.name}
            self.assertEqual(tree(child), before)
            adv = child / 'adventure'
            proof = json.loads((adv / 'plague-cavern-build.json').read_bytes())
            parent = child.parent / proof['parent']
            self.assertEqual(tree(parent), proof['parentFiles'])
            for name in ('plague.mjs', 'plague-session.mjs', 'plague-disease.mjs', 'native.mjs',
                         'casting_inventory.mjs', 'turn_authority.mjs', 'native_payments.mjs'):
                name = name.replace('plague-disease', 'plague_disease')
                self.assertEqual((adv / name).read_bytes(), (parent / 'adventure' / name).read_bytes())
            self.assertEqual(json.loads((adv / 'plague-cavern-sources.json').read_bytes()), plague_cavern_rules.evidence())
            subprocess.run(['node', '--v8-pool-size=1', 'tests/adventure_plague_cavern.mjs', str(child)],
                           cwd=ROOT, check=True, timeout=90)
            self.assertEqual(tree(child), before)
            self.assertEqual(tree(parent), proof['parentFiles'])
