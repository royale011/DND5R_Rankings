"""Cold public cards, exact source pointers, and negative release tests."""
from collections import Counter
from copy import deepcopy
import json
import unittest

from strength.adventure import book_exceptions as audit, sheet_lineage
from strength.adventure.access_evidence import PublicSources, sha
from strength.adventure.inputs import full_vocabulary
from strength.adventure.source_review import JointWitnesses
from strength.resources.cold_cards import options
from strength.resources.schema import pack


GAP = 'Wizard choices or acquisitions absent from actual book positions'


class Observer(JointWitnesses):
    """Capture the original inputs behind the *actual* JointWitnesses gap."""
    def __init__(self, identity, modules):
        super().__init__(identity, modules)
        self.modules = modules
        self.examples = []
        self.origins = []
        self.metadata = []
        from character_spells import loadout
        self.loadout = loadout.__wrapped__.__code__
        self.spellmetadata = modules[2].spellmetadata.__wrapped__.__code__

    def _raw(self, frame, row, owner, trail):
        observed = self.typed.get(frame)
        try:
            super()._raw(frame, row, owner, trail)
        except sheet_lineage.Gap as exc:
            if str(exc) == GAP:
                card = frame.f_locals['c']
                sheet = json.loads(observed)
                missing = set(sheet['chosen']) - set(sheet['book'])
                before = pack([sheet, row, sorted(missing)])
                proof = audit.verify(card.key, card.lv, sheet, row, missing, self.modules)
                if pack([sheet, row, sorted(missing)]) != before:
                    raise AssertionError('book audit mutated an original typed position')
                self.examples.append((card, sheet, deepcopy(row), missing, proof))
            raise  # original witness still reports the original gap

    def observe(self, frame, event, result):
        if event == 'return' and result and frame.f_code in (self.loadout, self.spellmetadata):
            env = frame.f_locals
            if env['key'] == audit.MISSILES and env['lv'] in (3, 4):
                card = env['c']
                prefix = (env['lv'], card.sheet, env['invest'], env['related'])
                if frame.f_code is self.loadout:
                    self.origins.append((*prefix, env.get('charged'), env.get('drop'),
                                         env.get('replacements'), tuple(result[0]), frozenset(result[4])))
                else:
                    self.metadata.append((*prefix, 'Flawed Reconstruction' in env['custom'],
                                          'Flawed Reconstruction' in env['flex'],
                                          'Flawed Reconstruction' in env['book']))
        super().observe(frame, event, result)


class BookExceptions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.examples, cls.final, cls.origins, cls.metadata = {}, {}, [], []
        with full_vocabulary() as modules:
            from character_spells import loadout
            # Keep these actual call receipts cold even in a larger test suite.
            # Caches change neither selectors nor producer implementations.
            loadout.cache_clear()
            modules[2].spellmetadata.cache_clear()
            for key in audit.PRINTS:
                observer = Observer(key, modules)
                cls.final[key] = Counter()
                for level in range(1, 21):
                    profiles = observer.produce(options, key, level, 0, 0)
                    for _, alternatives in profiles:
                        for profile in alternatives:
                            review = observer.audit(profile)
                            if review['reason'] != 'raw_profile: ' + GAP:
                                continue
                            observed = {e[4]['rawSha256'] for e in observer.examples
                                        if e[0].lv == level and 'rawSha256' in e[4]}
                            if not set(p['steps'][0]['after'] for p in review['paths']) <= observed:
                                raise AssertionError('final alternative lost its original raw input')
                            cls.final[key][level] += 1
                if key == audit.MISSILES:
                    observer.produce(options, key, 3, 0, 0, variant='related')
                cls.examples[key] = observer.examples
                cls.origins.extend(observer.origins)
                cls.metadata.extend(observer.metadata)

    def test_preserves_all_133_original_lineage_gaps(self):
        self.assertEqual(self.final[audit.INVENTION], {
            5: 4, 6: 4, 7: 4, 8: 9, 9: 12, 10: 9, 11: 9, 12: 8, 13: 8,
            14: 8, 15: 8, 16: 8, 17: 8, 18: 8, 19: 8, 20: 12,
        })
        self.assertEqual(self.final[audit.MISSILES], {3: 2, 4: 2})
        self.assertEqual(self.final[audit.BIOMANCY], {5: 2})
        for key, examples in self.examples.items():
            for card, sheet, raw, missing, proof in examples:
                with self.subTest(key=key, level=card.lv, missing=sorted(missing)):
                    self.assertFalse(proof['verified'] or proof['paymentAuthority'])
                    self.assertEqual(proof['classification'], 'producer-gap', proof['reason'])
                    self.assertEqual(proof['missing'], sorted(missing))
                    self.assertEqual(proof['rawSha256'], sha(pack(raw).encode()))
                    self.assertEqual(proof['sheetSha256'], sha(pack(sheet).encode()))
                    self.assertEqual(json.loads(json.dumps(proof, allow_nan=False)), proof)
                    self.assertTrue(all(n['typedPositions'] == ['chosen'] for n in proof['spells']))

    def test_reckless_tables_not_preparations(self):
        public = PublicSources()
        _, sheet, raw, missing, proof = next(e for e in self.examples[audit.INVENTION]
                                             if e[0].lv == 5 and e[3] == {'Counterspell'})
        self.assertFalse(missing & set(raw['longBook']))
        reckless = proof['grants'][0]
        self.assertEqual(reckless['sourceRef'], public.at(audit.PRINTS[audit.INVENTION][0], '/subclassFeature/15')[1])
        self.assertEqual(reckless['missingNamedByFeature'], [])
        self.assertEqual(len(reckless['activeTableCells']), 25)
        cell = next(r for r in reckless['activeTableCells'] if r['resource'] == 'Fireball')
        ref = cell['sourceRef']
        self.assertEqual(public.at(ref['path'], ref['pointer']), (['4', '{@spell fireball}'], ref))
        # RNG face 4 appears as an always grant despite being neither a level
        # gate nor a preparation. Check the separate random action rules too.
        self.assertIn('Fireball', sheet['always'])
        self.assertTrue(any(r['name'] == 'Reckless Casting' and r.get('requiresBlindDraw')
                            for r in raw['publication']['rules']))
        later = next(e[4] for e in self.examples[audit.INVENTION] if e[0].lv == 14)
        self.assertTrue(later['grants'][1]['unlocked'] and later['grants'][2]['unlocked'])
        self.assertTrue(all(not g['acquisition'] for g in later['grants']))

    def test_missile_named_entry_is_not_shatter_or_flawed_reconstruction(self):
        public = PublicSources()
        samples = self.examples[audit.MISSILES]
        _, sheet, _, _, proof = next(e for e in samples if e[0].lv == 3 and e[3] == {'Shatter'})
        grant = proof['grants'][0]
        self.assertIn('Magic Missile', sheet['book'])
        self.assertNotIn('Magic Missile', sheet['chosen'])
        self.assertFalse(grant['coversMissing'])
        for key in ('freeEntryRef', 'freeCastRef'):
            r = grant[key]
            self.assertEqual(public.at(r['path'], r['pointer'])[1], r)
        adept = next(x for e in samples for x in e[4]['grants'] if x['feature'] == 'Evocation Adept')
        self.assertFalse(adept['selectionProven'] or adept['coversMissing'])
        for related in (False, True):
            _, _, raw, _, p = next(e for e in samples if e[0].related == related and e[3] == {'Flawed Reconstruction'})
            spell = p['spells'][0]
            self.assertIn('Flawed Reconstruction', raw['longBook'])
            self.assertIn('projectionConflict', spell)
            ref = spell['spellRef']
            rec, actual = public.at(ref['path'], ref['pointer'])
            self.assertEqual(actual, ref)
            self.assertIn({'name': 'Wizard', 'source': 'XPHB'}, rec['classes']['fromClassList'])
        # Same real level and investment: the mixed card fails to find a
        # payer, but its generic fill still inserts the name. Scout pays a
        # real acquisition; level 4 mixed pays with an actual new book pick.
        n = 'Flawed Reconstruction'
        self.assertTrue(any(r[:7] == (3, '混合卡', True, False, False, None, [n]) and
                            n in r[7] and n not in r[8] for r in self.origins))
        self.assertTrue(any(r[:7] == (3, '侦察卡', True, False, True, 'Misty Step', [n]) and
                            n in r[7] and n in r[8] for r in self.origins))
        self.assertTrue(any(r[:7] == (4, '混合卡', True, False, True, 'Knock', [n]) and
                            n in r[7] and n in r[8] for r in self.origins))
        self.assertIn((3, '混合卡', True, False, True, True, False), self.metadata)

    def test_biomancy_discount_is_not_acquisition(self):
        _, sheet, raw, missing, proof = self.examples[audit.BIOMANCY][0]
        self.assertEqual(missing, {'Kinetic Jaunt'})
        grant = proof['grants'][0]
        self.assertEqual(grant['printedLevel'], 2)
        self.assertEqual(grant['producerRoute'], 'expanded list only')
        self.assertFalse(grant['acquisition'])
        self.assertIn('Haste', sheet['expanded'])
        self.assertNotIn('Kinetic Jaunt', sheet['expanded'])
        self.assertNotIn('Kinetic Jaunt', raw['longBook'])
        owners = proof['spells'][0]['listRefs']
        public = PublicSources()
        self.assertEqual({public.at(r['path'], r['pointer'])[0]['source'] for r in owners}, {'PHB', 'XPHB'})

    def test_mismatched_inputs_fail_closed_and_receipts_do_not_share_refs(self):
        card, sheet, raw, missing, old = self.examples[audit.MISSILES][0]
        with full_vocabulary() as modules:
            for identity, level, typed, raw_arg, deficit in (
                (card.key, card.lv, sheet, raw, set()),
                (card.key, card.lv, sheet, raw, missing | {'Magic Missile'}),
                (card.key, card.lv, {**sheet, 'chosen': sheet['chosen'] * 2}, raw, missing),
                (audit.BIOMANCY, card.lv, sheet, raw, missing),
                (card.key, card.lv + 1, sheet, raw, missing),
                (card.key, card.lv, sheet, {**raw, 'hitDieCount': card.lv}, missing),
                (card.key, card.lv, sheet, {**raw, 'prepCapacity': 0}, missing),
                ('Wizard/Magic Missile Mage/ValdaSpire24', card.lv, sheet, raw, missing),
            ):
                result = audit.verify(identity, level, typed, raw_arg, deficit, modules)
                self.assertFalse(result['verified'])
                self.assertNotIn('rawSha256', result)
            first = audit.verify(card.key, card.lv, sheet, raw, missing, modules)
            first['sourceRef']['sha256'] = 'different'
            first['grants'][0]['spellRef']['pointer'] = '/bad'
            self.assertEqual(audit.verify(card.key, card.lv, sheet, raw, missing, modules), old)
