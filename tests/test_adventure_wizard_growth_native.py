"""Materialize fixed and initially derived Wizard alternatives together. No saved sheets."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from strength.adventure import inputs, party_edition, source_access
from test_adventure_wizard_growth import GROWTH, PREP

ROOT = Path(__file__).resolve().parents[1]


class InitialGrowthParty(unittest.TestCase):
    def test_exact_pick_choice_schema(self):
        pick = 'Wizard:9:2:1:1:0'
        with tempfile.TemporaryDirectory() as work:
            for bad in ({'Wizard:9:2:1:0:0': {}}, [], {pick: {'prepared': []}},
                        {pick: dict(growth=GROWTH, prepared=PREP, profile={})}):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    party_edition.build(work, [pick], growth_choices=bad)
            path = Path(work)/'choices.json'
            path.write_text('{"pick": {}, "pick": {}}')
            with self.assertRaisesRegex(ValueError, 'duplicate'):
                party_edition.growth_file(path)

    def test_cold_cli_and_native_slot(self):
        inp = inputs.produce('Wizard', 9, window=2, stock=1)
        projection = source_access.build('Wizard', 9, window=2, stock=1)
        family = next(i for i, r in enumerate(projection['profiles']) if r['alternatives'][0]['featureEvidence'])
        pick = f'Wizard:9:2:1:{family}:0'
        fixed = 'Wizard:9:2:1:0:0'
        parent = party_edition.join(pick, inp, projection)
        self.assertNotIn('Passwall', parent['access']['representedSpellbook'])
        self.assertNotIn('Passwall', parent['profile']['known'])
        with tempfile.TemporaryDirectory() as work:
            file = Path(work)/'choices.json'
            file.write_text(json.dumps({pick: dict(growth=GROWTH, prepared=PREP)}))
            out = subprocess.check_output([sys.executable, '-m', 'strength.adventure.party_edition',
                    '--work', work, '--pick', pick, '--pick', fixed, '--growth-choices', str(file)], cwd=ROOT, text=True).strip()
            packet = json.loads((Path(out)/'packet.json').read_bytes())
            sel, other = packet['selections'][pick], packet['selections'][fixed]
            child, access = sel['sourcePacket'], sel['access']
            proof = child['parent']
            for k in ('sourceId', 'projectionSha256', 'inputSha256', 'producerSha256', 'pointer', 'familyWeight'):
                self.assertEqual(proof[k], parent[k], k)
            self.assertEqual(proof['accessSha256'], source_access.stamp(parent['access']))
            self.assertEqual(proof['profileSha256'], source_access.stamp(parent['profile']))
            self.assertEqual(child['phase'], 'initial-build-before-briefing')
            self.assertEqual(child['scribing']['status'], 'unsupported')
            self.assertEqual(sel['familyWeight'], parent['familyWeight'])
            self.assertEqual(sel['parentProducers'], projection['producers'])
            self.assertEqual(sel['producerSha256'], child['producer']['sha256'])
            self.assertEqual(sel['inputSha256'], source_access.stamp(child))
            self.assertEqual(sel['projectionSha256'], source_access.stamp(access))
            self.assertEqual(access['profile_sha256'], source_access.stamp(sel['profile']))
            self.assertEqual(sel['inputSha256'], access['input_sha256'])
            self.assertEqual(sel['sourceId'], f"{child['edition']}:{sel['inputSha256']}#/profile")
            self.assertNotEqual(sel['sourceId'], parent['sourceId'])
            self.assertNotEqual(sel['inputSha256'], parent['inputSha256'])
            self.assertEqual([[s['uid'] for s in row['spells']] for row in child['journal']], GROWTH)
            self.assertEqual(child['ordinaryPrepared'], sorted(PREP))
            self.assertEqual(sel['profile'], child['profile'])
            for k in ('stat', 'evocation', 'gear', 'ac', 'hp', 'save', 'dc', 'skills', 'free', 'mastery'):
                self.assertEqual(sel['profile'][k], parent['profile'][k], k)
            self.assertEqual(access['featureEvidence'], parent['access']['featureEvidence'])
            for ref in (child['rules']['growthRef'], child['rules']['preparationRef'], *projection['sources']):
                self.assertIn(ref, packet['sources'])
            # Same cached input/other alternative, not a mutated shared access/world.
            original = party_edition.join(fixed, inp, projection)
            self.assertEqual(source_access.stamp(other['profile']), source_access.stamp(original['profile']))
            self.assertEqual(other['access'], original['access'])
            self.assertEqual(other['inputSha256'], proof['inputSha256'])
            self.assertEqual(source_access.stamp(packet['world']), source_access.stamp(inp['world']))
            subprocess.run(['node', 'tests/adventure_wizard_growth_native.mjs', out, pick, fixed], cwd=ROOT, check=True)


if __name__ == '__main__':
    unittest.main()
