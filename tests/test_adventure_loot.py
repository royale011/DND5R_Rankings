"""Build from cold public sources and verify the derived native edition."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure import adventure_loot, module_loot_review
from strength.adventure.live_pilot import HERE, ROOT, tree


class AdventureLoot(unittest.TestCase):
    def test_source_pins_and_module_printings(self):
        result = adventure_loot.evidence()
        self.assertEqual(len(result['indexScopes']), 23)
        self.assertEqual(result['sites']['shrine'], ['legacy-web-scroll', 'legacy-spider-scroll'])
        self.assertEqual(result['defs']['legacy-web-scroll']['spellUid'], 'Web|PHB')
        self.assertEqual(result['defs']['web-scroll']['spellUid'], 'Web|XPHB')
        self.assertEqual(result['defs']['shatter-scroll']['spellUid'], 'Shatter|XPHB')
        for ref in result['refs'].values():
            self.assertTrue(ref['sourceId'].startswith('5etools-src/data/'))
            self.assertTrue(ref['pointer'].startswith('/'))
            self.assertEqual(len(ref['objectSha256']), 64)
        self.assertEqual([sum(x['counts'].values()) for x in result['earned']], [11, 34, 30, 25])

    def test_cold_native_behavior_and_immutable_ancestors(self):
        paths = [HERE / 'casting_inventory.mjs', HERE / 'rmi.mjs', HERE / 'session.mjs', ROOT / module_loot_review.CATALOGUE]
        originals = [p.read_bytes() for p in paths]
        with tempfile.TemporaryDirectory() as tmp:
            edition = adventure_loot.build(tmp)
            self.assertEqual(edition, adventure_loot.build(tmp))
            packet = json.loads((edition / 'adventure/loot-evidence.json').read_bytes())
            self.assertEqual(packet['inputs'], adventure_loot.evidence()['inputs'])
            self.assertIn(b'bindLoot', (edition / 'adventure/casting_inventory.mjs').read_bytes())
            self.assertNotIn(b'bindLoot', originals[0])
            before = tree(edition)
            subprocess.run(['node', '--v8-pool-size=1', 'tests/adventure_loot.mjs', str(edition)],
                           cwd=ROOT, check=True, timeout=90)
            self.assertEqual(tree(edition), before)
            self.assertEqual([p.read_bytes() for p in paths], originals)

    def test_direct_diagnostic(self):
        with tempfile.TemporaryDirectory() as tmp:
            edition = adventure_loot.build(tmp)
            output = subprocess.check_output(['node', '--v8-pool-size=1', str(edition / 'adventure/adventure_loot.mjs'), '--diagnostic'],
                                             cwd=ROOT, text=True, timeout=90)
            result = json.loads(output)
            self.assertIn('not global bounds', result['scope'])
            self.assertEqual(result['upper']['fallback']['counts']['earned'], {'uncommon': 3})
            self.assertEqual(result['lower']['module']['prior'], 'not reconstructed')


if __name__ == '__main__':
    unittest.main()
