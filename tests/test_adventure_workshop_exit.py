"""Verify the child and its immutable ancestors, then execute the real Node API."""
import json
import os
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from strength.adventure import workshop_edition, workshop_exit_edition, workshop_exit_rules
from strength.adventure.live_pilot import ROOT, sha, tree


class WorkshopExit(unittest.TestCase):
    def test_cold_two_room_withdrawal(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, DND5R_SOURCE_ONLY_ROSTER='1'):
            parent = workshop_edition.build(tmp)
            packet = json.loads((parent/'workshop.json').read_bytes())
            originals = [parent, *(parent.parent/packet[k] for k in ('originalParty', 'native'))]
            before = [tree(p) for p in originals]
            out = workshop_exit_edition.build(tmp)
            self.assertNotEqual(out, parent)
            self.assertEqual(out, workshop_exit_edition.build(tmp))
            self.assertEqual(out.name, sha((out/'manifest.json').read_bytes()))
            child = json.loads((out/'exit.json').read_bytes())
            self.assertEqual(child['parent'], parent.name)
            self.assertEqual(child['sourceCommit'], packet['sourcesCommit'])
            self.assertFalse(child['rankEligible'])
            self.assertEqual(child['rules'], workshop_exit_rules.sources())
            self.assertEqual(packet['rules']['Counterspell']['row']['source'], 'PHB')
            self.assertEqual(child['rules']['Counterspell']['row']['source'], 'XPHB')
            for script, edition in [('adventure_workshop_exit.mjs', out), ('adventure_workshop.mjs', parent)]:
                subprocess.run(['node', '--v8-pool-size=1', f'tests/{script}', str(edition)], cwd=ROOT, check=True, timeout=90)
            self.assertEqual([tree(p) for p in originals], before)


if __name__ == '__main__':
    unittest.main()
