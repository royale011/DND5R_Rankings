"""Exercise the real public cold cards, the projection, and the planner (no ledger)."""
from copy import deepcopy
import json
import subprocess
import unittest
from unittest.mock import patch

from strength.adventure import inputs, maverick, source_access, source_census
from strength.adventure.access_evidence import ROOT
from strength.adventure.card_evidence import AccessSources
from strength.adventure.source_inventory import SourceReader, pointer

KEY = maverick.IDENTITY


class MaverickTests(unittest.TestCase):
    def test_canonical_rule_is_not_a_table_of_gifts_or_a_breakthrough(self):
        public = AccessSources()
        feature, ref = maverick.pinned(public, 'book', 'spells')
        self.assertEqual((feature['name'], feature['level'], ref['pointer']), ('Maverick Spells', 3, '/subclassFeature/11'))
        self.assertIn('one cantrip', feature['entries'][0])
        self.assertIn('additional number of spells equal to your', feature['entries'][1])
        self.assertIn('Artificer, Cleric, and Wizard', feature['entries'][1])
        final, _ = maverick.pinned(public, 'book', 'finalBreakthrough')
        self.assertIn('spell contained in your Prototype', final['entries'][0])
        with inputs.full_vocabulary():
            import casting_book
            self.assertEqual(casting_book.grant_rows(KEY), ())

    def test_all_actual_levels_and_alternatives(self):
        reader = SourceReader(ROOT)

        def resolve(ref):
            digest, document = reader.read_file(ref['path'])
            self.assertEqual(digest, ref['sha256'])
            return pointer(document, ref['pointer'])

        for level in range(1, 21):
            packet = source_access.build(KEY, level)
            raw = inputs.produce(KEY, level)
            self.assertEqual(packet['input_sha256'], source_access.stamp(raw))
            for row, family in zip(packet['profiles'], raw['profiles'], strict=True):
                self.assertEqual(row['weight'], family['weight'])
                for a, p in zip(row['alternatives'], family['alternatives'], strict=True):
                    with self.subTest(level=level, family=a['family'], alternative=a['alternative']):
                        self.assertEqual(a['profile_sha256'], source_access.stamp(p))
                        self.assertIsNotNone(a['planner'], a['gaps'])
                        plan = a['planner']
                        original = set(p['releasable'])
                        self.assertCountEqual(plan['profile']['releasable'], original)
                        occ = a['occupancy']
                        self.assertEqual(occ['confirmedVacancies'], 0)
                        self.assertEqual(occ['namedInterchangeable'], len(original))
                        parent = resolve(a['classRef'])
                        self.assertEqual(parent['source'], 'EFA')
                        base = parent['preparedSpellsProgression'][level-1]
                        pb = 0 if level < 3 else 2 + (level-1)//4
                        self.assertEqual(base + pb, occ['rulePreparationLimit'])
                        self.assertEqual(base + pb, plan['profile']['prepCapacity'])
                        self.assertEqual(occ['reportedLimit'], p['prepCapacity'])
                        self.assertFalse({'ordinary', 'chosen', 'capacity'} & {g['basis'] for g in a['gaps']})
                        if level < 3:
                            self.assertNotIn('maverickPreparations', a)
                            self.assertNotIn('maverick-spells', a['grantBasis'].values())
                            continue
                        proof = a['maverickPreparations']
                        self.assertEqual(proof['baseLimit'], resolve(proof['baseProgressionRef']))
                        self.assertEqual(proof['bonusLimit'], int(resolve(proof['proficiencyRef'])))
                        self.assertEqual(proof['selectionProducer']['pointer'], 'maverick_prepared')
                        self.assertIn(proof['selectionProducer'], packet['producers'])
                        self.assertEqual(resolve(proof['featureRef'])['name'], 'Maverick Spells')
                        self.assertEqual(proof['baseSelections'], p['releasable'][:base])
                        extra = proof['bonusSelections']
                        self.assertCountEqual(extra, p['releasable'][base:])
                        self.assertEqual(len(extra), pb)
                        self.assertEqual(plan['alwaysPrepared'], [])
                        self.assertCountEqual(plan['profile']['known'], original)
                        self.assertEqual(tuple(resolve(proof['slotsRef'])), tuple(p['slots']))
                        for name, pick in extra.items():
                            member = resolve(pick['membershipRef'])
                            self.assertIn((member['name'], member['source']),
                                          [('Artificer', 'EFA'), ('Cleric', 'XPHB'), ('Wizard', 'XPHB')])
                            spell = resolve(a['prints'][name]['sourceRef'])
                            self.assertEqual(name, spell['name'])
                            self.assertGreater(spell['level'], 0)
                            self.assertGreater(p['slots'][spell['level']-1], 0)
                        cross = extra.keys() - a['inventory'].keys()
                        self.assertCountEqual([g['resource'] for g in plan['grants']
                                               if a['grantBasis'][g['id']] == 'maverick-spells'], cross)
                        for g in plan['grants']:
                            if g['resource'] in cross:
                                self.assertEqual((g['route'], g['acquisition'], g['sourceRef']),
                                                 ('prepared', 'class-list', proof['featureRef']))
                        # The producer records ordinary cantrips but no independent
                        # subclass cantrip pick. Do not spend a leveled position on it.
                        acquired = {g['resource'] for g in plan['grants'] if g['acquisition']=='acquired'}
                        self.assertEqual(acquired, set(p['publication']['cantrip']))
                        self.assertTrue(original.isdisjoint(acquired))
                        rejected = (set(p['known']) | {n for n, rank in p['publication']['prototypes']}) - original - acquired
                        self.assertTrue(rejected.isdisjoint(plan['profile']['known']))
                        if level == 10:
                            self.assertEqual(set(extra), {'Healing Word', 'Shield', 'Counterspell', 'Revivify'})
                            self.assertIn('Revivify', a['inventory'])

    def test_level_ten_census_and_planner(self):
        case = source_census.one(KEY, 10)
        self.assertEqual(case['status'], 'projected')
        self.assertFalse(case['ranking_eligible'])
        self.assertEqual(len(case['alternatives']), 9)
        self.assertTrue(all(a['status'] != 'unsupported' for a in case['alternatives']))
        packet = source_access.build(KEY, 10)
        # Project fixtures: two hypothetical completed long rests. Drop and
        # restore a real preparation; no new initial grant, free cast or vacancy.
        js = '''
        import assert from 'node:assert/strict';
        import fs from 'node:fs';
        import {createCapabilityCatalog} from './strength/adventure/capabilities.mjs';
        import {createPreparationPlanner} from './strength/adventure/preparation.mjs';
        const packet=JSON.parse(fs.readFileSync(0)), catalog=createCapabilityCatalog({...packet,adapters:[]});
        for(const row of packet.profiles) for(const alt of row.alternatives){
          const actorId='artificer', planner=createPreparationPlanner({catalog,actorId,...alt.planner});
          const f=alt.maverickPreparations;
          function swap(id,from,to){
            planner.registerWindowGrant({id,sourceRef:f.spellcastingRef,actorId,eventId:id,windowKind:'long-rest',
              accessRoute:'class-list',cls:'Artificer',minLevel:10,maxLevel:10,remainingChanges:1,
              eligiblePool:[to],capacity:13,mode:'replace'});
            const token=planner.openWindow({id,actorId,kind:'long-rest',completed:true},id);
            planner.commitPrep(token,{ordinaryPrepared:planner.access.ordinaryPrepared.map(n=>n===from?to:n),formulaPrepared:[]});
          }
          assert.equal(planner.access.ordinaryPrepared.length,13);
          assert(!planner.access.prepared.includes('Fireball')); // a prototype is not preparation
          swap('first','Shield','Alarm');
          assert(!planner.access.classListPrepared.includes('Shield'));
          swap('second','Alarm','Shield');
          assert(planner.access.classListPrepared.includes('Shield'));
          assert.equal(planner.access.ordinaryPrepared.length,13);
        }'''
        subprocess.run(['node', '--v8-pool-size=1', '--input-type=module', '-e', js], cwd=ROOT,
                       input=json.dumps(packet).encode(), check=True)

    def test_reject_bad_or_unwitnessed_positions_even_when_the_total_fits(self):
        # These edits are *negative test fixtures*, not proposed revisions to
        # the historical choice. All membership tests use real public prints.
        with inputs.full_vocabulary() as modules:
            witnesses = maverick.Witnesses(KEY, modules)
        packet = witnesses.produce(inputs.produce, KEY, 10)
        raw = packet['profiles'][0]['alternatives'][0]
        actual = witnesses.find(raw)
        self.assertIsNotNone(actual)
        public = AccessSources()
        with inputs.full_vocabulary() as modules:
            def project(p, sheet):
                with patch.object(witnesses, 'find', return_value=sheet):
                    return source_access.project(packet, p, 0, 0, modules, public, witnesses)

            def reject(base, bonus, reason, **fields):
                p, sheet = deepcopy(raw), deepcopy(actual)
                choices = base + bonus
                p.update(releasable=choices, prepCapacity=len(choices), known=sorted(set(raw['known']) | set(choices)))
                p.update(fields)
                sheet.update(chosen=choices, base=base, bonus=bonus)
                result = project(p, sheet)
                self.assertIsNone(result['planner'])
                self.assertEqual(result['status'], 'unsupported')
                self.assertIn(reason, result['gaps'][-1]['reason'])

            base, extra = actual['base'], actual['bonus']
            reject(base[:-1], extra + ['Bless'], 'two preparation limits')   # 8+5, still 13
            reject(base + ['Alarm'], extra[:-1], 'two preparation limits')   # 10+3, still 13
            reject(['Shield', *base[1:]], ['Alarm', *extra[1:-1], 'Revivify'], 'two preparation limits')  # duplicate Shield
            reject(['Bless', *base[1:]], extra, 'base preparation')  # first 9 are EFA-only
            reject(base, [*extra[:-1], 'Pass without Trace'], 'three-list membership')
            reject(base, [*extra[:-1], 'Heal'], 'slot ranks')
            reject(base, [*extra[:-1], 'Guidance'], 'slot ranks')
            reject(base, extra, 'two preparation limits', pb=5)
            reject(base, extra, 'two preparation limits', prepCapacity=14)
            self.assertIsNone(project(raw, None)['planner'])
            self.assertIsNone(witnesses.find(dict(raw, known=raw['known'] + ['Bless'])))
            # Missing book pin cannot be replaced by a matching count or identity.
            with patch.dict(maverick.PINS['book'], sha256='0'*64):
                self.assertIsNone(project(raw, actual)['planner'])


if __name__ == '__main__':
    unittest.main()
