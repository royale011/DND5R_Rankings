"""Cold chapter import, real Node execution, and immutable ancestor verification."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure import reseal_edition, reseal_rules
from strength.adventure.live_pilot import ROOT, sha, tree


class ResealCold(unittest.TestCase):
    def test_chapter_ten(self):
        with tempfile.TemporaryDirectory() as tmp:
            child = reseal_edition.build(tmp)
            manifest = (child / 'manifest.json').read_bytes()
            expected = {**json.loads(manifest), 'manifest.json': child.name}
            self.assertEqual(sha(manifest), child.name)
            self.assertEqual(tree(child), expected)
            adv = child / 'adventure'
            origin = json.loads((adv / 'reseal-origin.json').read_bytes())
            parent = Path(tmp) / origin['parent']
            parent_bytes = (parent / 'manifest.json').read_bytes()
            parent_tree = {**json.loads(parent_bytes), 'manifest.json': parent.name}
            self.assertEqual(tree(parent), parent_tree)
            self.assertEqual(tuple(origin['picks']), reseal_edition.PICKS)
            self.assertEqual(json.loads((adv / 'reseal-rules.json').read_bytes()), reseal_rules.evidence())
            self.assertFalse((parent / 'adventure/reseal.mjs').exists())
            # The child uses exactly the original Session, Actor and payment IO.
            for file in ('session_core.mjs', 'native.mjs', 'party_source.mjs', 'native_payments.mjs'):
                self.assertEqual((adv / file).read_bytes(), (parent / 'adventure' / file).read_bytes())
            subprocess.run(['node', '--v8-pool-size=1', 'tests/adventure_reseal.mjs', str(child)],
                           cwd=ROOT, check=True, timeout=90)
            self.assertEqual(tree(child), expected)
            self.assertEqual(tree(parent), parent_tree)
