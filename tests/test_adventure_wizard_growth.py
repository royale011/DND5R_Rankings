"""One pre-briefing alternative from a real, paid Evocation Adept Card."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import unittest

from strength.adventure import inputs, party_edition, source_access
from strength.adventure.wizard_growth import select_base

ROOT = Path(__file__).resolve().parents[1]
stamp = source_access.stamp
# These are explicit player choices, not results of a book/menu search. The
# supplement pick consumes a normal growth position and needs its SCC proof.
NAMES = [['Mage Armor', 'Magic Missile', 'Shield', 'Detect Magic', 'Alarm', 'Sleep'],
         ['Feather Fall', 'Silvery Barbs'], ['Web', 'Misty Step'], ['Knock', 'Invisibility'],
         ['Counterspell', 'Dispel Magic'], ['Haste', 'Hypnotic Pattern'], ['Dimension Door', 'Arcane Eye'],
         ['Polymorph', 'Greater Invisibility'], ['Passwall', 'Teleportation Circle']]
GROWTH = [[n + ('|SCC' if n == 'Silvery Barbs' else '|XPHB') for n in row] for row in NAMES]
PREP = [n for row in NAMES for n in row][:13] + ['Passwall']


class WizardGrowthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packet = inputs.produce('Wizard', 9, window=2, stock=1)
        cls.projection = source_access.build('Wizard', 9, window=2, stock=1)
        cls.family = next(i for i, r in enumerate(cls.projection['profiles'])
                          if r['alternatives'][0]['planner']['alwaysPrepared'])
        cls.original = party_edition.join(f'Wizard:9:2:1:{cls.family}:0', cls.packet, cls.projection)
        cls.branch = staticmethod(select_base(cls.packet, cls.family, 0))

    def test_commit_one_build_and_verify_parent_and_evidence(self):
        base = self.original
        self.assertNotIn('Passwall', base['access']['representedSpellbook'])
        result = self.branch(growth=GROWTH, prepared=PREP)
        child, a = result['sourcePacket'], result['access']
        parent, p = child['parent'], child['profile']
        self.assertEqual(parent['inputSha256'], stamp(self.packet))
        self.assertEqual(parent['projectionSha256'], stamp(self.projection))
        self.assertEqual(parent['profileSha256'], stamp(base['profile']))
        self.assertEqual(parent['accessSha256'], stamp(base['access']))
        self.assertEqual(parent['cardWitness'], base['access']['cardWitness'])
        self.assertEqual(parent['pointer'], base['pointer'])
        self.assertEqual(stamp(p), a['profile_sha256'])
        self.assertEqual(stamp(child), result['sourcePacketSha256'])
        self.assertEqual(stamp(child), a['input_sha256'])
        self.assertEqual(stamp(a), result['accessSha256'])
        self.assertNotEqual(parent['profileSha256'], stamp(p))
        self.assertIsNone(a['cardWitness'])  # old witness does not vouch for new acquisitions
        self.assertEqual(base['familyWeight'], child['familyWeight'])
        for field, value in base['profile'].items():
            if field not in ('known', 'releasable', 'ritual', 'longBook', 'shortBook', 'flex', 'taskPermissions'):
                self.assertEqual(value if field != 'slots' else list(value), p[field], field)
        self.assertTrue(p['evocation'] and p['gear'])
        self.assertTrue(base['profile']['taskPermissions']['familiar'])
        self.assertFalse(p['taskPermissions']['familiar'])
        self.assertEqual(a['featureEvidence'], base['access']['featureEvidence'])
        self.assertEqual(a['membershipEvidence'], base['access']['membershipEvidence'])
        self.assertEqual(a['planner']['alwaysPrepared'], base['access']['planner']['alwaysPrepared'])
        self.assertEqual(set(p['known']), set(PREP) | set(a['planner']['alwaysPrepared']))
        self.assertFalse(child['acquisition_search_complete'])
        self.assertEqual(child['scribing']['status'], 'unsupported')

        # Read the evidence from disk with the party reader (checks the file hashes).
        read = party_edition.read_ref
        rules = child['rules']
        counts, slots = read(rules['growthRef']), read(rules['slotsRef'])
        self.assertEqual(read(rules['preparationRef']), 14)
        self.assertEqual(read(rules['features']['Spellcasting'])['classSource'], 'XPHB')
        self.assertEqual(read(rules['alwaysPreparedRef'])['name'], 'Always-Prepared Spells')
        replay = []
        for i, row in enumerate(child['journal']):
            self.assertEqual((row['wizardLevel'], row['allowance'], row['slots']), (i+1, counts[i], slots[i]))
            self.assertEqual(len(row['spells']), counts[i])
            replay.append([sp['uid'] for sp in row['spells']])
            for sp in row['spells']:
                m = sp['membershipEvidence']
                raw, owner = read(m['spellRef']), read(m['membershipRef'])
                self.assertEqual(sp['uid'], raw['name'] + '|' + raw['source'])
                self.assertEqual((owner['name'], owner['source']), ('Wizard', 'XPHB'))
                self.assertEqual(sp['rank'], raw['level'])
                self.assertGreater(slots[i][sp['rank']-1], 0)
        self.assertEqual(replay, GROWTH)
        again = self.branch(growth=replay, prepared=child['ordinaryPrepared'])
        self.assertEqual(again, result)
        self.assertEqual(stamp(self.packet), base['inputSha256'])

    def test_strict_planner_only_the_new_book_and_independent_feat(self):
        result = self.branch(growth=GROWTH, prepared=PREP)
        a = result['access']
        by_basis = lambda basis: {g['resource'] for g in a['planner']['grants'] if a['grantBasis'][g['id']] == basis}
        owned = set().union(*NAMES)
        self.assertEqual(by_basis('spellbook'), owned)
        self.assertEqual(by_basis('wizard-ritual'), {'Detect Magic', 'Alarm'})
        self.assertEqual(by_basis('evocation-adept-always'), set(a['planner']['alwaysPrepared']))
        self.assertFalse(owned & by_basis('evocation-adept-always'))
        self.assertEqual(a['representedSpellbook'], sorted(owned))
        self.assertIn('Find Familiar', by_basis('elective') - owned)
        self.assertFalse(any(g['acquisition'] == 'class-list' for g in a['planner']['grants']))
        self.assertEqual(a['occupancy']['confirmedVacancies'], 0)
        code = '''
import fs from 'node:fs';
import assert from 'node:assert/strict';
import {createCapabilityCatalog} from './strength/adventure/capabilities.mjs';
import {createPreparationPlanner} from './strength/adventure/preparation.mjs';
const result = JSON.parse(fs.readFileSync(0));
const catalog = createCapabilityCatalog({edition:result.edition, sources:result.sources, adapters:[]});
const s = createPreparationPlanner({catalog, actorId:'initial', ...result.access.planner}).access;
assert.equal(s.ordinaryPrepared.length, 14); assert.equal(s.prepCapacity, 14);
assert.equal(s.alwaysPrepared.length, 5); assert.equal(s.prepared.length, 19);
assert(s.ordinaryPrepared.includes('Passwall')); assert(!s.longBook.includes('Shatter'));
assert.equal(s.longBook.length, 22); assert.deepEqual(s.shortBook, s.longBook);
assert(!s.classListPrepared.length && !s.fullLongPreparation);
'''
        subprocess.run(['node', '--input-type=module', '-e', code], cwd=ROOT,
                       input=json.dumps(result).encode(), check=True)

    def test_can_acquire_a_feat_overlap_only_by_spending_a_growth_pick(self):
        growth = deepcopy(GROWTH)
        growth[8][1] = 'Wall of Force|XPHB'
        r = self.branch(growth=growth, prepared=PREP)
        a = r['access']
        self.assertEqual(len(a['representedSpellbook']), 22)
        self.assertIn('Wall of Force', a['representedSpellbook'])
        self.assertIn('Wall of Force', a['planner']['alwaysPrepared'])
        self.assertNotIn('Wall of Force', a['planner']['profile']['known'])
        self.assertNotIn('Teleportation Circle', a['representedSpellbook'])
        with self.assertRaisesRegex(ValueError, 'always-prepared'):
            self.branch(growth=growth, prepared=[*PREP[:-1], 'Wall of Force'])

    def test_reject_invalid_acquisitions(self):
        cases = [(0, 'Passwall|XPHB'), (6, 'Passwall|XPHB'), (8, 'Wish|XPHB'),
                 (2, 'Cure Wounds|XPHB'), (0, 'Alarm|PHB'), (4, 'Made Up|XPHB'),
                 (1, 'Shield|XPHB'), (0, 'Light|XPHB'), (1, 'made-up scroll'), (1, {'copied': 'Passwall'})]
        for idx, bad in cases:
            with self.subTest(idx=idx, bad=bad), self.assertRaises(ValueError):
                growth = deepcopy(GROWTH)
                growth[idx][0] = bad
                self.branch(growth=growth, prepared=PREP)
        for idx in (0, 1, 8):
            for more in (False, True):
                growth = deepcopy(GROWTH)
                if more:
                    growth[idx].append('Chromatic Orb|XPHB')  # feat isn't a seventh/third acquisition
                else:
                    growth[idx].pop()
                with self.subTest(idx=idx, more=more), self.assertRaisesRegex(ValueError, 'exactly'):
                    self.branch(growth=growth, prepared=PREP)
        with self.assertRaisesRegex(ValueError, 'chronological'):
            self.branch(growth=GROWTH[1:], prepared=PREP)

    def test_reject_unpaid_ordinary_preparations(self):
        for prep, why in ((PREP + ['Haste'], 'exactly'), (PREP[:-1], 'exactly'),
                          ([*PREP[:-1], PREP[0]], 'duplicate'), ([*PREP[:-1], 'Find Familiar'], 'acquired'),
                          ([*PREP[:-1], 'Shatter'], 'acquired')):
            with self.subTest(why=why), self.assertRaisesRegex(ValueError, why):
                self.branch(growth=GROWTH, prepared=prep)

    def test_authenticate_entire_input_and_detach_outputs(self):
        forged = deepcopy(self.packet)
        forged['profiles'][self.family]['alternatives'][0]['stat'][3] += 1
        with self.assertRaisesRegex(ValueError, 'complete source input'):
            select_base(forged, self.family, 0)
        # A real nested producer cache alias, not just a modified JSON copy.
        time = self.packet['world']['spells']['Passwall']['time']
        before = time['number']
        try:
            time['number'] += 100
            with self.assertRaisesRegex(ValueError, 'complete source input'):
                select_base(self.packet, self.family, 0)
        finally:
            time['number'] = before
        result = self.branch(growth=GROWTH, prepared=PREP)
        result['sourcePacket']['profile']['stat'].clear()
        result['access']['featureEvidence'].clear()
        result['sourcePacket']['journal'][0]['spells'][0]['membershipEvidence'].clear()
        self.assertEqual(stamp(self.packet), self.original['inputSha256'])
        fresh = self.branch(growth=GROWTH, prepared=PREP)
        self.assertEqual(fresh['accessSha256'], stamp(fresh['access']))
        self.assertEqual(result['sourcePacketSha256'], stamp(fresh['sourcePacket']))
        self.assertTrue(fresh['access']['featureEvidence'])

    def test_starting_level_has_no_memorize_menu(self):
        p = inputs.produce('Wizard', 1)
        child = select_base(p, 0, 0)(growth=GROWTH[:1], prepared=NAMES[0][:4])
        plan = child['access']['planner']['profile']
        self.assertEqual(plan['prepCapacity'], 4)
        self.assertEqual(set(plan['longBook']), set(NAMES[0]))
        self.assertEqual(plan['shortBook'], [])
        self.assertNotIn('Memorize Spell', child['sourcePacket']['rules']['features'])

    def test_reject_other_chassis_and_special_selections(self):
        for level in (18, 20):
            with self.assertRaisesRegex(ValueError, 'Mastery/Signature'):
                select_base(inputs.produce('Wizard', level), 0, 0)
        with self.assertRaisesRegex(ValueError, 'BASE Wizard'):
            select_base(inputs.produce('Cleric', 9), 0, 0)
        with self.assertRaisesRegex(ValueError, 'indices'):
            select_base(self.packet, True, 0)


if __name__ == '__main__':
    unittest.main()
