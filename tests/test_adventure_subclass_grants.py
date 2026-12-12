"""Cold source compiler and a single materialized multi-member Party."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure import inputs, source_access, subclass_casting, subclass_grants
from strength.adventure.party_edition import build, feature_rows, join, qualify, read_ref
from strength.adventure.native_edition import source_rows

ROOT = Path(__file__).resolve().parents[1]


class SubclassGrants(unittest.TestCase):
    def test_cold_registry_and_distinct_members(self):
        active = {
            'Cleric/Light Domain/XPHB': (4, 5),
            'Cleric/Trickery Domain/XPHB': (5,),
            'Cleric/War Domain/XPHB': (7,),
            'Warlock/Archfey Patron/XPHB': (3,),
            'Warlock/Celestial Patron/XPHB': (3, 4, 5),
            'Warlock/Great Old One Patron/XPHB': (9, 10),
            'Wizard/Abjurer/XPHB': (9, 10),
            'Wizard/Diviner/XPHB': (10,),
            'Wizard/Illusionist/XPHB': (5, 6),
            'Sorcerer/Aberrant Sorcery/XPHB': (3, 6, 9),
            'Sorcerer/Clockwork Sorcery/XPHB': (3, 5),
            'Sorcerer/Draconic Sorcery/XPHB': (3, 9),
        }
        self.assertEqual(active.keys(), subclass_grants.SUBJECTS.keys())
        light = 'Cleric/Light Domain/XPHB:5:1:1:1:0'
        picks = [f'{identity}:{level}:0:0:0:0' for identity, levels in active.items() for level in (2, *levels)]
        picks += [light, 'Wizard:5:0:0:0:0', 'Warlock/Fiend Patron/XPHB:5:0:0:0:0']
        with tempfile.TemporaryDirectory() as work:
            for wrong in ('Wizard/Illusionist/PHB', 'Wizard/Illusionist', 'Sorcerer/Wild Magic/XPHB'):
                with self.assertRaisesRegex(ValueError, 'unreviewed subject'):
                    build(work, [wrong+':3:0:0:0:0'], subclass_registry=True)
            with self.assertRaisesRegex(ValueError, 'unreviewed subject'):
                build(work, [light])
            with self.assertRaisesRegex(ValueError, 'distinct explicit picks'):
                build(work, [light, light], subclass_registry=True)
            out = build(work, picks, subclass_registry=True)
            packet = json.loads((out/'packet.json').read_text())
            for pick in picks[:-2]:
                s = packet['selections'][pick]
                self.assertEqual(source_access.stamp(s['access']), s['accessSha256'])
                self.assertEqual(source_access.stamp(s['profile']), s['access']['profile_sha256'])
                rows = subclass_grants.compile_registry(s['identity'], s['subclass'], s['level'])
                if s['level'] == 2:
                    self.assertEqual(rows, ())
                    self.assertEqual(s['subclass']['features'], [])
                for witness in s['subclassGrantEvidence'].values():
                    if 'uidRef' in witness:
                        uid = read_ref(witness['uidRef'])
                        self.assertIn(uid.split('|')[0], read_ref(witness['textRef']).casefold())
                        self.assertLessEqual(witness['unlockedAt'], s['level'])
            self.assertEqual(set(subclass_casting.SUBJECTS), {
                'Wizard/Evoker/XPHB', 'Cleric/Life Domain/XPHB', 'Warlock/Fiend Patron/XPHB', 'Rogue/Arcane Trickster/XPHB'})
            self._negative_joins(light, packet['selections'][light])
            subprocess.run(['node', '--v8-pool-size=1', 'tests/adventure_subclass_grants.mjs', str(out)], cwd=ROOT, check=True)

    def _negative_joins(self, pick, actual):
        identity = pick.split(':')[0]
        inp = inputs.produce(identity, 5, window=1, stock=1)
        projection = source_access.build(identity, 5, window=1, stock=1)
        s = join(pick, inp, projection, subclass_registry=True)
        for field in ('projectionSha256', 'inputSha256', 'access', 'profile', 'familyWeight'):
            self.assertEqual(json.loads(json.dumps(s[field])), actual[field])
        with self.assertRaisesRegex(ValueError, 'wrong selected window'):
            join(pick, inp, {**projection, 'window': 0}, subclass_registry=True)
        with self.assertRaisesRegex(ValueError, 'unreviewed registry subject'):
            subclass_grants.compile_registry('Wizard/Theurgy/UA', s['subclass'], 5)
        sub = s['subclass']
        with self.assertRaisesRegex(ValueError, 'duplicate or inactive'):
            subclass_grants.compile_registry(identity, {**sub, 'features': sub['features']*2}, 5)
        with self.assertRaisesRegex(ValueError, 'wrong pinned subclass'):
            subclass_grants.compile_registry(identity, {**sub, 'subjectRef': sub['baseRef']}, 5)
        with self.assertRaisesRegex(ValueError, 'missing active pinned feature'):
            subclass_grants.compile_registry(identity, {**sub, 'features': []}, 5)

        spells = list(source_rows('5etools-src/data/spells/spells-xphb.json', 'spell', lambda _: True))
        features = list(feature_rows('Cleric'))
        # Corrupt the derived projection before joining as an independent
        # cross-check: real subject/hash with a different real printing fails.
        wrong = deepcopy(projection)
        a = wrong['profiles'][1]['alternatives'][0]
        a['prints']['Fireball']['sourceRef'] = a['prints']['Daylight']['sourceRef']
        bad = join(pick, inp, wrong, subclass_registry=True)
        qualify(bad, spells, features, inp['world'])
        self.assertNotIn('Fireball', bad['transactionAccess']['planner']['alwaysPrepared'])
        self.assertIn('Daylight', bad['transactionAccess']['planner']['alwaysPrepared'])
        self.assertTrue(any(g['resource'] == 'Fireball' and 'exact printing' in g['reason'] for g in bad['bindingGaps']))
        self.assertFalse(any(r['resource'] == 'Fireball' for r in bad['transactionAccess']['planner']['grants']))

        a = wrong['profiles'][1]['alternatives'][0]
        grant = next(g for g in a['planner']['grants'] if g['resource'] == 'Daylight' and a['grantBasis'][g['id']] == 'always')
        a['planner']['grants'].append({**grant, 'id': 'duplicate-source-position'})
        a['grantBasis']['duplicate-source-position'] = 'always'
        bad = join(pick, inp, wrong, subclass_registry=True)
        with self.assertRaisesRegex(ValueError, 'duplicate projected authorization'):
            qualify(bad, spells, features, inp['world'])
        forged = deepcopy(s)
        forged['profile']['known'].append('Wish')
        with self.assertRaisesRegex(ValueError, 'changed joined registry selection'):
            qualify(forged, spells, features, inp['world'])
