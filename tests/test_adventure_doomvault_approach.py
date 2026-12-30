"""Cold import the selectable 2E approach and run its public Node tests."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

from strength.adventure import doomvault_approach_edition, doomvault_edition
from strength.adventure.doomvault_approach_rules import OBJECTIVES, PARENT, extra_sources
from strength.adventure.live_pilot import ROOT, sha, tree


class DoomvaultApproach(unittest.TestCase):
    def test_cold_child_and_unchanged_ancestors(self):
        with tempfile.TemporaryDirectory() as work:
            parent = doomvault_edition.build(work)
            base = json.loads((parent/'doomvault.json').read_bytes())
            ancestors = {p: tree(p) for p in (parent, *(Path(work)/base[k] for k in ('native', 'relocation')))}
            with mock.patch.object(doomvault_edition, 'build', return_value=parent):
                child = doomvault_approach_edition.build(work)
            packet = json.loads((child/'doomvault.json').read_bytes())
            self.assertNotEqual(child, parent)
            self.assertEqual(packet['parent'], parent.name)
            self.assertEqual(ancestors[parent]['doomvault.mjs'], PARENT)
            self.assertEqual(ancestors[parent]['objectives.mjs'], OBJECTIVES)
            self.assertEqual(sha((child/'manifest.json').read_bytes()), child.name)
            for name in ('session.mjs', 'own-turn-binding.mjs', 'keyed_gates.mjs', 'card_contracts.mjs'):
                self.assertEqual((child/name).read_bytes(), (parent/name).read_bytes())
            self.assertEqual(packet['card'], base['card'])
            self.assertEqual(packet['rules'], {**base['rules'], **extra_sources()})
            self.assertFalse(packet['rankEligible'])
            subprocess.run(['node', '--v8-pool-size=1', 'tests/adventure_doomvault_approach.mjs', str(child)],
                           cwd=ROOT, check=True, timeout=100)
            self.assertEqual({p: tree(p) for p in ancestors}, ancestors)


if __name__ == '__main__':
    unittest.main()
