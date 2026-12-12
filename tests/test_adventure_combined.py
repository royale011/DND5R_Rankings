"""Offline regression for the addressed shared-party composition (not a rating)."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure import combined_edition, obstacle_edition, party_battle_edition, relocation_edition
from strength.adventure.live_pilot import sha, tree

ROOT = Path(__file__).resolve().parents[1]


class CombinedEdition(unittest.TestCase):
    def test_one_addressed_party_session_and_receipt(self):
        with tempfile.TemporaryDirectory() as work:
            edition = combined_edition.build(work)
            data = json.loads((edition/'combined.json').read_bytes())
            parent = edition.parent/data['native']
            self.assertFalse(data['rankEligible'])
            for path in (edition, parent):
                manifest = (path/'manifest.json').read_bytes()
                self.assertEqual(path.name, sha(manifest))
                self.assertEqual(tree(path), dict(json.loads(manifest), **{'manifest.json': path.name}))
            packet = json.loads((parent/'packet.json').read_bytes())
            self.assertEqual(packet['edition'], party_battle_edition.EDITION)
            self.assertEqual(set(packet['selections']), set(combined_edition.PICKS))
            wizard = packet['selections'][combined_edition.PICKS[0]]
            self.assertIn('Passwall|XPHB', [r['uid'] for r in wizard['sourcePacket']['journal'][8]['spells']])
            self.assertIn('Teleport|XPHB', [r['uid'] for r in wizard['sourcePacket']['journal'][12]['spells']])
            for name, key, pinned in (('obstacle', 'prints', obstacle_edition.rules()),
                                      ('relocation', 'rules', relocation_edition.sources())):
                dep = json.loads((edition/f'{name}.json').read_bytes())
                self.assertEqual(dep['native'], parent.name)
                self.assertEqual(dep[key], pinned)
            frozen = tree(parent)
            subprocess.run(['node', 'tests/adventure_combined.mjs', str(edition), str(parent)], cwd=ROOT, check=True, timeout=60)
            self.assertEqual(tree(parent), frozen)
            # The joint entry must not silently load a replaced handler at the
            # same nominal address. Only alter the disposable test copy.
            with (edition/'obstacle.json').open('ab') as f:
                f.write(b'\n')
            proc = subprocess.run(['node', str(edition/'combined_route.mjs')], cwd=ROOT,
                                  capture_output=True, text=True, timeout=60)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn('changed relocation member: obstacle.json', proc.stderr)


if __name__ == '__main__':
    unittest.main()
