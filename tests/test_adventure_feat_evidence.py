"""Exact feat receipts from the public cold input, not fabricated character sheets."""
import hashlib
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from strength.adventure import feat_evidence as feats, inputs, source_review
from strength.adventure.source_access import stamp

ADEPT = {'Chromatic Orb', 'Shatter', 'Fireball', 'Vitriolic Sphere', 'Wall of Force'}
BARD = 'Bard/College of Lore/XPHB'
WIZARD = 'Wizard/Evoker/XPHB'
FIGHTER = 'Fighter/Eldritch Knight/XPHB'
ROGUE = 'Rogue/Arcane Trickster/XPHB'
WARLOCK = 'Warlock/Fiend Patron/XPHB'


class OfficialSubjectFeatEvidence(unittest.TestCase):
    def test_older_publication_must_bind_the_actual_xphb_class_and_history(self):
        r=feats.review('Sorcerer/Divine Soul/XGE',10)
        self.assertEqual(r['status'],'reviewed')
        self.assertTrue(r['composition'])
        self.assertEqual(r['composition']['selectedRef'],r['subjectRef'])
        self.assertEqual(r['baseRef']['path'],'5etools-src/data/class/class-sorcerer.json')
        self.assertTrue(any(o['accepted'] for o in r['options']))
        for option in r['options']:
            for proof in option['accepted'].values():
                self.assertEqual(proof['basis'],'evocation-adept-always')
                self.assertTrue(all(h['acquiredAt']>=4 for h in proof['histories']))
        for name in ('Paladin/Oath of the Ebon Blade/WoW','Ranger/Demon Hunter/WoW',
                     'Wizard/Theurgy/Life Domain/XPHB'):
            self.assertFalse(feats.review(name,10)['options'])

    def test_third_caster_monk_uses_own_printed_table(self):
        key='Monk/Warrior of the Mystic Arts/AU'
        for level,unlocked in ((4,1),(11,2),(20,4)):
            r=feats.review(key,level)
            self.assertEqual(r['status'],'reviewed')
            self.assertEqual(max(len(o['accepted']) for o in r['options']),unlocked)
            for o in r['options']:
                for p in o['accepted'].values():
                    self.assertLessEqual(p['rank'],unlocked)
                    self.assertIn('subclassTableGroups',p['currentSlotRowRef']['pointer'])
                    for h in p['histories']:
                        self.assertEqual(h['prerequisiteRef']['pointer'],'/subclassFeature/61')

    def bound(self, identity, level, **kwargs):
        packet = inputs.produce(identity, level, **kwargs)
        r = feats.review_at(identity, level, **kwargs) if kwargs else feats.review(identity, level)
        self.assertEqual(r['input_sha256'], stamp(packet))
        self.assertEqual(r['status'], 'reviewed', r.get('reason'))
        self.assertEqual(json.loads(json.dumps(r, allow_nan=False)), r)
        exact = [(i, j, p) for i, g in enumerate(packet['profiles']) for j, p in enumerate(g['alternatives'])]
        self.assertEqual(len(r['options']), len(exact))
        for o, (i, j, p) in zip(r['options'], exact):
            self.assertEqual((o['family'], o['alternative'], o['profile_sha256']), (i, j, stamp(p)))
            self.assertEqual(o['unresolved'], [])
            self.assertLessEqual(o['accepted'].keys(), set(p['known']))
            yield o, p

    def test_complete_rank_five_receipts_and_ordinary_overlap(self):
        seen_ordinary_fireball = False
        for identity in ('Sorcerer/Clockwork Sorcery/XPHB', WIZARD, BARD, 'Cleric/Light Domain/XPHB'):
            with self.subTest(identity=identity):
                rows = list(self.bound(identity, 9))
                self.assertTrue(any(p['evocation'] for _, p in rows))
                for o, p in rows:
                    self.assertEqual(o['accepted'].keys(), ADEPT if p['evocation'] else set())
                    if not p['evocation'] and 'Fireball' in p['known']:
                        seen_ordinary_fireball = True
                    for name, proof in o['accepted'].items():
                        self.assertEqual(proof['basis'], 'evocation-adept-always')
                        self.assertTrue(proof['histories'])
                        for k in ('sourceRef', 'bookRef', 'uidRef', 'rowRef', 'spellRef', 'currentSlotRowRef'):
                            ref = proof[k]
                            self.assertEqual(hashlib.sha256(Path(ref['path']).read_bytes()).hexdigest(), ref['sha256'])
                        spell_ref = proof['spellRef']
                        index = int(spell_ref['pointer'].split('/')[-1])
                        printing = json.loads(Path(spell_ref['path']).read_bytes())['spell'][index]
                        self.assertEqual((printing['name'], printing['source'], printing['level']),
                                         (name, 'XPHB', proof['rank']))
        self.assertTrue(seen_ordinary_fireball)

    def test_rank_edges_and_printed_third_caster_prerequisites(self):
        cases = [(WIZARD, 3, set()), (WIZARD, 4, {'Chromatic Orb', 'Shatter'}),
                 (WARLOCK, 4, {'Chromatic Orb', 'Shatter'}),
                 (WARLOCK, 5, {'Chromatic Orb', 'Shatter', 'Fireball'}),
                 ('Paladin/Oath of Devotion/XPHB', 5, {'Chromatic Orb', 'Shatter'}),
                 (FIGHTER, 4, {'Chromatic Orb'}), (ROGUE, 7, {'Chromatic Orb', 'Shatter'})]
        for identity, level, expected in cases:
            with self.subTest(identity=identity, level=level):
                rows = list(self.bound(identity, level))
                self.assertEqual(any(p['evocation'] for _, p in rows), bool(expected))
                for o, p in rows:
                    self.assertEqual(o['accepted'].keys(), expected if p['evocation'] else set())
                    for proof in o['accepted'].values():
                        self.assertLessEqual(proof['firstLevel'], level)
                        if identity in (FIGHTER, ROGUE):
                            self.assertIn('/subclassTableGroups/', proof['currentSlotRowRef']['pointer'])
                            for h in proof['histories']:
                                self.assertTrue(h['prerequisiteRef']['pointer'].startswith('/subclassFeature/'))
                        elif identity == WARLOCK:
                            self.assertIn('/rows/', proof['currentSlotRowRef']['pointer'])

    def test_grouping_survives_multiple_bodies_and_distinct_merged_histories(self):
        rows = list(self.bound('Druid/Circle of the Land/XPHB', 9, window=3, stock=2))
        self.assertTrue(any(o['alternative'] == 3 for o, _ in rows))
        for o, p in rows:
            self.assertEqual(o['accepted'].keys(), ADEPT if p['evocation'] else set())
        rows = list(self.bound(FIGHTER, 17, paid=True))
        merged = []
        for o, p in rows:
            for proof in o['accepted'].values():
                acquires = {h['acquiredAt'] for h in proof['histories']}
                if len(acquires) > 1:
                    merged.append(proof)
                if p.get('paidFeat') == 'Tactical Combatant':
                    self.assertNotIn(4, acquires)
                elif p['evocation']:
                    self.assertEqual(acquires, {4})
        self.assertTrue(merged)
        self.assertTrue(any(len(p['firstLevels']) > 1 and p['firstLevel'] is None for p in merged))

    def test_only_the_costed_actual_pact_cantrips(self):
        normal = list(self.bound(BARD, 1))
        self.assertTrue(all(not o['accepted'] for o, _ in normal))
        paid = list(self.bound(BARD, 9, window=3, stock=2, paid=True))
        for o, p in paid:
            self.assertEqual(p['paidFeat'], 'Fey Pact')
            self.assertEqual(o['accepted'].keys(), {'Guidance', 'Druidcraft'} | (ADEPT if p['evocation'] else set()))
            for n in ('Guidance', 'Druidcraft'):
                proof = o['accepted'][n]
                self.assertEqual((proof['basis'], proof['rank'], proof['firstLevel']), ('fey-pact-cantrip', 0, 1))
                self.assertEqual(proof['backgroundRef']['pointer'], '/background/0')
                self.assertTrue(all(h['selectedCantrips'] == ['Druidcraft', 'Guidance'] for h in proof['histories']))

    def test_fail_closed_on_unsupported_identity_and_wrong_printing(self):
        for identity in ('Wizard', 'Bard/College of Masks/ValdaPlayerPack2', 'Unknown/XPHB', 'Artificer/Alchemist/EFA'):
            with self.subTest(identity=identity):
                r = feats.review(identity, 9)
                self.assertEqual((r['status'], r['input_sha256'], r['options']), ('unproved', None, []))
        true_spell = feats.AccessSources.spell

        def wrong_printing(public, obj):
            record, ref = true_spell(public, obj)
            return (dict(record, source='PHB') if record['name'] == 'Shatter' else record), ref

        with patch.object(feats.AccessSources, 'spell', wrong_printing):
            r = feats.review(WIZARD, 4)
        self.assertEqual(r['status'], 'unproved')
        self.assertTrue(any(g.get('resource') == 'Shatter' for o in r['options'] for g in o['unresolved']))
        self.assertTrue(all('Shatter' not in o['accepted'] for o in r['options']))
        self.assertTrue(any('Chromatic Orb' in o['accepted'] for o in r['options']))

    def test_wrong_family_weights_do_not_borrow_other_receipts(self):
        produce = inputs.produce

        def wrong_weight(*args, **kwargs):
            packet = produce(*args, **kwargs)
            packet['profiles'][0]['weight'] *= 2
            return packet

        with patch.object(inputs, 'produce', wrong_weight):
            r = feats.review(WIZARD, 4)
        self.assertEqual((r['status'], r['options']), ('unproved', []))
        self.assertIn('weights', r['reason'])

    def test_old_review_keeps_the_same_input_and_issued_projection(self):
        before = source_review.build(WIZARD, 9)
        profile_fn, env = sys.getprofile(), os.environ.get('DND5R_SOURCE_ONLY_ROSTER')
        receipt = feats.review(WIZARD, 9)
        self.assertIs(sys.getprofile(), profile_fn)
        self.assertEqual(os.environ.get('DND5R_SOURCE_ONLY_ROSTER'), env)
        self.assertEqual(receipt['input_sha256'], before['input_sha256'])
        self.assertEqual([o['profile_sha256'] for o in receipt['options']],
                         [a['profile_sha256'] for g in before['profiles'] for a in g['alternatives']])
        self.assertEqual(before, source_review.build(WIZARD, 9))
