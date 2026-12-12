"""Exercise the actual projected Maverick card on the separate native edition."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure import maverick, maverick_rest, source_access
from strength.adventure.card_evidence import AccessSources
from strength.adventure.live_pilot import tree

ROOT = Path(__file__).resolve().parents[1]


class MaverickPreparation(unittest.TestCase):
    def test_current_projection_and_native_windows(self):
        picks = ['2:0:0', '3:0:0', '8:0:0', '9:0:0', '10:0:0', '15:0:0']
        with tempfile.TemporaryDirectory() as tmp:
            edition = maverick_rest.build(tmp, picks)
            before = tree(edition)
            packet = json.loads((edition / 'packet.json').read_text())
            self.assertEqual(set(packet['selections']), set(picks))
            self.assertNotEqual(packet['parent'], edition.name)
            selected = packet['selections']['10:0:0']
            projection = source_access.build(maverick.IDENTITY, 10)
            self.assertEqual(selected['projectionSha256'], source_access.stamp(projection))
            self.assertEqual(selected['access'], projection['profiles'][0]['alternatives'][0])
            self.assertEqual((len(selected['prepared']['base']), len(selected['prepared']['bonus'])), (9, 4))
            self.assertIn('Revivify', selected['prepared']['bonus'])
            self.assertNotIn('Revivify', selected['prepared']['base'])
            self.assertIn(['Fireball', 3], selected['profile']['publication']['prototypes'])
            self.assertNotIn('Fireball', selected['access']['planner']['profile']['releasable'])
            subprocess.run(['node', '--v8-pool-size=1', 'tests/adventure_maverick_rest.mjs', str(edition)],
                           cwd=ROOT, check=True)
            self.assertEqual(tree(edition), before)

    def test_rule_coordinates_and_membership(self):
        public = AccessSources()
        rules, menu = maverick_rest.rule_sources(public)

        def read(ref):
            obj, actual = public.at(ref['path'], ref['pointer'])
            self.assertEqual(actual, ref)
            return obj

        extra = read(rules['spells']['ref'])
        self.assertEqual(extra['level'], 3)
        self.assertIn('one cantrip', extra['entries'][0])
        self.assertIn('additional number of spells equal', extra['entries'][1])
        self.assertTrue(all(cls in extra['entries'][1] for cls in ('Artificer', 'Cleric', 'Wizard')))
        short = read(rules['shortRest']['ref'])
        self.assertEqual(short['level'], 9)
        self.assertIn('finish a {@variantrule Short Rest|XPHB}', short['entries'][0])
        self.assertIn('replace one of your prepared spells', short['entries'][0])
        self.assertIn('replacing any', read(rules['longChange'])['entries'][0])
        self.assertIn('focuses in hand', read(rules['tools'])['entries'][0])
        self.assertIn('another spell of the same level', read(rules['finalBreakthrough']['ref'])['entries'][0])
        self.assertIn('contained in your Prototype', read(rules['finalBreakthrough']['ref'])['entries'][0])
        self.assertNotIn('Pass without Trace', menu)
        self.assertEqual(menu['Heal']['rank'], 6)
        for name, entry in menu.items():
            spell = read(entry['print'])
            self.assertEqual((spell['name'], spell['source'], spell['level']), (name, 'XPHB', entry['rank']))
            self.assertTrue(entry['lists'])
            for slot in entry['lists']:
                member = read(slot['ref'])
                self.assertEqual(member['name'], slot['owner'])
                self.assertIn((member['name'], member['source']), maverick_rest.LISTS)


if __name__ == '__main__':
    unittest.main()
