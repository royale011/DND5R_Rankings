"""Cold source party and its independently addressed common-clock sibling."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PICKS = [f'{c}:5:0:0:0:0' for c in ('Wizard', 'Cleric', 'Warlock', 'Rogue')]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(manifest):
    return json.loads(manifest.read_bytes()) == {
        p.relative_to(manifest.parent).as_posix(): digest(p)
        for p in manifest.parent.rglob('*') if p.is_file() and p != manifest}


class SharedPartyDay(unittest.TestCase):
    def test_fresh_lifetime(self):
        with tempfile.TemporaryDirectory() as tmp:
            cmd = [sys.executable, '-m', 'strength.adventure.party_battle_edition', '--work', tmp]
            for pick in PICKS:
                cmd += ['--pick', pick]
            output = subprocess.check_output(cmd, cwd=ROOT, text=True, timeout=120,
                                             env={**os.environ, 'DND5R_SOURCE_ONLY_ROSTER':'1'})
            edition = Path(output.strip().splitlines()[-1]); packet = json.loads((edition/'packet.json').read_bytes())
            parent = Path(tmp)/packet['partyEdition']
            for directory in (edition, parent):
                self.assertEqual(directory.name, digest(directory/'manifest.json'))
                self.assertTrue(verify(directory/'manifest.json'))
                [inner] = directory.rglob('function-engine.json')
                self.assertTrue(verify(inner))
            self.assertEqual(digest(parent/packet['dayPath']), packet['originalDay'])
            self.assertEqual(digest(parent/packet['combatPath']), packet['originalCombat'])
            self.assertNotEqual(digest(edition/packet['dayPath']), packet['originalDay'])
            self.assertEqual(packet['selections'], json.loads((parent/'packet.json').read_bytes())['selections'])
            subprocess.run(['node', 'tests/adventure_party_battle.mjs', str(edition), *PICKS],
                           cwd=ROOT, check=True, timeout=120)
            for directory in (parent, edition):
                self.assertTrue(verify(directory/'manifest.json'))


if __name__ == '__main__':
    unittest.main()
