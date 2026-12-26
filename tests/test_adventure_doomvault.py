"""Cold source PCs/IO, real NPC holders, one Session and authored 2E boundaries."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure import doomvault_edition
from strength.adventure.live_pilot import ROOT, sha, tree


class SourceDoomvault(unittest.TestCase):
    def test_cold_keys_gates_and_actual_followup_delivery(self):
        with tempfile.TemporaryDirectory() as work:
            out = doomvault_edition.build(work)
            packet = json.loads((out/'doomvault.json').read_bytes())
            native = out.parent/packet['native']
            original = tree(native)
            self.assertEqual(packet['picks'], doomvault_edition.PICKS)
            self.assertEqual(packet['producer'], sha(Path(doomvault_edition.__file__).read_bytes()))
            self.assertEqual(sha((out/'session.mjs').read_bytes()), packet['derivedSession']['after'])
            self.assertEqual(packet['rules']['Necromancer']['row']['skill']['arcana'], '+7')
            self.assertEqual(packet['rules']['Commoner']['row']['hp']['average'], 4)
            self.assertFalse(packet['complete'])
            self.assertFalse(packet['rankEligible'])
            for key, (file, pointer, digest) in doomvault_edition.PINS.items():
                self.assertEqual(packet['rules'][key]['ref'], '5etools-src/data/'+file+'#'+pointer)
                self.assertEqual(packet['rules'][key]['sha256'], digest)
                self.assertEqual(packet['rules'][key]['documentSha256'], sha((ROOT/'5etools-src/data'/file).read_bytes()))
            subprocess.run(['node','tests/adventure_doomvault.mjs',str(out)], cwd=ROOT, check=True, timeout=120)
            self.assertEqual(tree(native), original)


if __name__ == '__main__':
    unittest.main()
