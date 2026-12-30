"""Test actual generated source picks and their independently addressed battle bridge."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from strength.adventure.party_battle_edition import BASE, NATIVE, build
from strength.adventure.live_pilot import sha
from test_adventure_party_battle import ROOT, digest, verify


class SharedPartyLevels(unittest.TestCase):
    def test_continuous_source_parties(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            picks = [f'{c}:{lv}:0:0:0:0' for lv in range(1, 21) for c in BASE]
            edition = build(work, picks)
            packet = json.loads((edition/'packet.json').read_bytes())
            parent = work/packet['partyEdition']
            native = (parent/packet['nativePath']).parent
            for name, pinned in NATIVE.items():
                self.assertEqual(sha((native/name).read_bytes().replace(b'\r\n', b'\n')), pinned, name)
            parent_manifest = (parent/'manifest.json').read_bytes()
            parent_packet = json.loads((parent/'packet.json').read_bytes())
            self.assertEqual(packet['selections'], parent_packet['selections'])
            self.assertEqual(packet['world'], parent_packet['world'])
            self.assertEqual(packet['sources'], parent_packet['sources'])
            self.assertEqual(packet['index'], parent_packet['index'])
            for directory in (edition, parent):
                self.assertEqual(directory.name, digest(directory/'manifest.json'))
                self.assertTrue(verify(directory/'manifest.json'))
                [inner] = directory.rglob('function-engine.json')
                self.assertTrue(verify(inner))
            subprocess.run(['node', 'tests/adventure_party_battle_levels.mjs', str(edition)], cwd=ROOT, check=True, timeout=120)
            # Tamper only a disposable copy at the same nominal address. The
            # bridge must refuse before enrolling even though the pick exists.
            damaged = work/'damage'/edition.name
            shutil.copytree(edition, damaged)
            with (damaged/'adventure/battle-levels.json').open('ab') as f:
                f.write(b'\n')
            subprocess.run(['node', 'tests/adventure_party_battle_levels.mjs', str(damaged), 'tampered'],
                           cwd=ROOT, check=True, timeout=120)
            self.assertEqual((parent/'manifest.json').read_bytes(), parent_manifest)
            for directory in (edition, parent):
                self.assertTrue(verify(directory/'manifest.json'))

    def test_selection_restrictions(self):
        with tempfile.TemporaryDirectory() as tmp:
            for pick in ('Evoker:1:0:0:0:0', 'Wizard:0:0:0:0:0', 'Wizard:21:0:0:0:0',
                         'Wizard:4:1:0:0:0', 'Wizard:4:0:1:0:0'):
                with self.subTest(pick=pick), self.assertRaisesRegex(ValueError, 'zero-window, zero-stock base'):
                    build(tmp, [pick])


if __name__ == '__main__':
    unittest.main()
