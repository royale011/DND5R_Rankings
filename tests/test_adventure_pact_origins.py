import unittest

from strength.adventure import inputs, pact_origins as origins, source_review
from strength.adventure.source_access import stamp

PUBLISHED = 'Warlock/Astral Griffon Patron/24GriffonsSaddlebag1'
FIEND = 'Warlock/Fiend Patron/XPHB'


def alternatives(report):
    return [a for g in report['profiles'] for a in g['alternatives']]


class PactOriginTest(unittest.TestCase):
    def test_exact_default_input_and_real_producer_paths(self):
        for identity, level in [('Warlock', 1), (FIEND, 7), (PUBLISHED, 2), (PUBLISHED, 7)]:
            with self.subTest(identity=identity, level=level):
                packet = inputs.produce(identity, level)
                report = origins.review(identity, level)
                self.assertEqual(report['input_sha256'], stamp(packet))
                self.assertEqual(len(report['profiles']), len(packet['profiles']))
                self.assertFalse(report['payment_authority'])
                self.assertFalse(report['ranking_eligible'])
                for i, (g, original) in enumerate(zip(report['profiles'], packet['profiles'])):
                    self.assertEqual(g['weight'], original['weight'])
                    self.assertEqual(len(g['alternatives']), len(original['alternatives']))
                    for j, (a, raw) in enumerate(zip(g['alternatives'], original['alternatives'])):
                        self.assertEqual((a['family'], a['alternative'], a['profile_sha256']), (i, j, stamp(raw)))
                        self.assertTrue(a['paths'] and all(a['paths']))
                        for n in (origins.MAGIC, origins.FAMILIAR):
                            spell = a['spells'][n]
                            self.assertTrue(spell['exact_print'])
                            self.assertEqual(spell['fields'], ['known', 'mastery', 'ritual'])
                            self.assertEqual([r['basis'] for r in spell['origins']], [origins.TOME])
                            self.assertFalse(spell['admissions'])
                            self.assertTrue(any('rest-end' in gap for gap in spell['unresolved']))
                        if identity == PUBLISHED:
                            for path in a['paths']:
                                if level == 2:
                                    self.assertEqual(path['actor']['identity'], 'Warlock')
                                else:
                                    self.assertEqual(path['actor']['identity'], identity)
                                    inherited = path['entries'][origins.FAMILIAR]['inherited']
                                    self.assertEqual(inherited['actor']['identity'], 'Warlock')
                self.assertEqual(stamp(inputs.produce(identity, level)), report['input_sha256'])

    def test_whispers_threshold_and_legacy_projection_are_not_choice(self):
        self.assertFalse(any('known' in a['spells'][origins.DEAD]['fields']
                             for a in alternatives(origins.review('Warlock', 6))))
        report = origins.review('Warlock', 7)
        old = source_review.build('Warlock', 7)
        self.assertEqual(old['input_sha256'], report['input_sha256'])
        self.assertEqual(report['invocation_progression'], [1, 3, 3, 3, 5, 5, 6])
        seen = set()
        for a, legacy in zip(alternatives(report), alternatives(old), strict=True):
            self.assertEqual(a['profile_sha256'], legacy['profile_sha256'])
            grants = {(g['resource'], legacy['grantBasis'][g['id']], g['acquisition'])
                      for g in legacy['planner']['grants']}
            for n, e in a['spells'].items():
                if 'legacyProjection' in e:
                    row = e['legacyProjection']
                    self.assertIn((n, row['basis'], 'acquired'), grants)
                    self.assertFalse(row['verified'])
                self.assertFalse(e['admissions'])
            dead = a['spells'][origins.DEAD]
            seen.add(bool(dead['origins']))
            if dead['origins']:
                self.assertEqual(dead['legacyProjection']['basis'], 'whispers')
                self.assertTrue(all(p['actor']['sheet'] == '侦察卡' for p in a['paths']))
                self.assertTrue(any('replacement history' in gap for gap in dead['unresolved']))
        self.assertEqual(seen, {False, True})

    def test_original_patron_spell_not_whispers_or_list_option(self):
        before = alternatives(origins.review(origins.UNDEAD, 4))
        self.assertTrue(all('known' not in a['spells'][origins.DEAD]['fields'] for a in before))
        for level in (5, 7):
            for a in alternatives(origins.review(origins.UNDEAD, level)):
                e = a['spells'][origins.DEAD]
                self.assertEqual(e['fields'], ['known'])
                self.assertEqual(e['patronRule']['kind'], 'always-prepared')
                self.assertEqual([r['basis'] for r in e['admissions']], ['Undead Spells'])
                self.assertFalse(e['origins'])
        for a in alternatives(origins.review(origins.UNDYING, 7)):
            e = a['spells'][origins.DEAD]
            self.assertEqual(e['patronRule']['kind'], 'expanded-list-only')
            self.assertFalse(e['admissions'])

    def test_prints_costs_and_fail_closed(self):
        report = origins.review('Warlock', 1)
        ff, dm, dead = (report['prints'][n] for n in (origins.FAMILIAR, origins.MAGIC, origins.DEAD))
        self.assertEqual(ff['time'], [{'number': 1, 'unit': 'hour'}])
        self.assertEqual(ff['components']['m']['cost'], 1000)  # source uses copper pieces
        self.assertTrue(ff['components']['m']['consume'])
        self.assertTrue(dm['ritual'] and ff['ritual'])
        self.assertNotIn('m', dm['components'])
        self.assertFalse(dead['ritual'])
        self.assertEqual(dead['components']['m'], 'burning incense')
        self.assertIn('one Magic action, no slot, normal components', report['invocation_routes'][origins.CHAIN]['costs'])
        self.assertTrue(report['ruleRefs']['legacyWhispers']['pointer'].endswith('/229'))
        a = alternatives(report)[0]['spells']
        self.assertIn('ordinaryEligibilityRef', a[origins.MAGIC])
        self.assertNotIn('ordinaryEligibilityRef', a[origins.FAMILIAR])
        # An intact public rule may not repair a missing alternative or foreign print.
        a = alternatives(origins.review(origins.UNDEAD, 5))[0]
        patron = ('always-prepared', a['spells'][origins.DEAD]['patronRule']['refs'])
        for paths, exact in [(a['paths']+[None], True), (a['paths'], False)]:
            e = origins._spell_evidence(origins.DEAD, {'known': [origins.DEAD]}, paths, exact, None,
                                        patron, origins.UNDEAD, 5)
            self.assertFalse(e['admissions'])
            self.assertTrue(e['unresolved'])
        for identity, level in [('Wizard', 7), ('Warlock', True), ('Warlock', 0)]:
            with self.assertRaises(ValueError):
                origins.review(identity, level)


if __name__ == '__main__':
    unittest.main()
