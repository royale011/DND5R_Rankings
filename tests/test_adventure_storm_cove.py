"""Cold addressed 2D child with unchanged Storm v2 and source ancestors."""
import json
import subprocess
import tempfile
import unittest

from strength.adventure import storm_cove_edition as cove
from strength.adventure.live_pilot import ROOT, encode, sha, tree


class SourceStormCove(unittest.TestCase):
    def test_cold_day_and_unchanged_parent(self):
        with tempfile.TemporaryDirectory() as work:
            child = cove.build(work)
            packet = json.loads((child/'storm_cove.json').read_bytes())
            parent = child.parent/packet['parent']
            native = parent.parent/json.loads((parent/'storm.json').read_bytes())['native']
            originals = tree(parent), tree(native)
            self.assertNotEqual(child, parent)
            self.assertEqual(parent.name, sha((parent/'manifest.json').read_bytes()))
            self.assertEqual(packet['parentStormSha256'], sha((parent/'storm.mjs').read_bytes()))
            for key, (file, pointer, digest) in cove.PINS.items():
                row = packet['rules'][key]
                self.assertEqual(row['ref'], '5etools-src/data/'+file+'#'+pointer)
                self.assertEqual(row['sha256'], digest)
                self.assertEqual(sha(encode(row['row'])), digest)
            for name in ['session.mjs', 'own-turn-binding.mjs', 'storm.json', 'card_contracts.mjs']:
                self.assertEqual((child/name).read_bytes(), (parent/name).read_bytes())
            subprocess.run(['node', '--v8-pool-size=1', 'tests/adventure_storm_cove.mjs', str(child)],
                           cwd=ROOT, check=True, timeout=150)
            self.assertEqual((tree(parent), tree(native)), originals)
        with self.assertRaisesRegex(ValueError, 'unreviewed Storm parent'):
            cove.extend(b'not the reviewed parent')


if __name__ == '__main__':
    unittest.main()
