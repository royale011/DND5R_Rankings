"""Residual known-name provenance against the public publication snapshot."""
from copy import deepcopy
import json
import sys
import unittest

from strength.adventure import book_exceptions, known_proof as audit
from strength.adventure.access_evidence import ROOT, PublicSources, pathref
from strength.adventure.source_access import stamp


class KnownProof(unittest.TestCase):
    def test_theurgy_rule_heading_is_not_a_json_pointer_or_cleric_grant(self):
        from strength.adventure import mapped_access as mapping
        for identity in ('Wizard/Theurgy/Life Domain/XPHB','Wizard/Theurgy/Ambition Domain (PSA)/PSA'):
            review=audit.review(identity,7)
            self.assertTrue(review['options'])
            for row in review['options']:
                rule,domain,initiate,ua=[review['refs'][i] for i in row['mappedAuthority']]
                self.assertEqual(rule,pathref(ROOT/mapping.RULE,mapping.HEADING))
                self.assertEqual(initiate,pathref(ROOT/mapping.RULE,mapping.INITIATE))
                self.assertTrue(domain['pointer'].startswith('/subclass/'))
                self.assertTrue(ua['pointer'].startswith('/subclass/'))
                self.assertFalse(row['accepted'])

    @classmethod
    def setUpClass(cls):
        cls.invention = audit.review(book_exceptions.INVENTION, 5)
        cls.biomancy = audit.review(book_exceptions.BIOMANCY, 5)
        cls.watcher = audit.review('Paladin/Oath of the Watchers/TCE', 7)
        cls.fiend = audit.review('Warlock/Fiend Patron/XPHB', 17)
        cls.missile = audit.review(book_exceptions.MISSILES, 5)
        cls.submitted = audit._submitted(book_exceptions.INVENTION, 5, None)

    def test_wire_receipt_and_exact_submitted_hashes(self):
        report, packet, _, _ = self.submitted
        pairs = list(audit._pairs(report, packet, book_exceptions.INVENTION, 5))
        result = self.invention
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        self.assertEqual(result['input_sha256'], stamp(packet))
        self.assertEqual(len(pairs), len(result['options']))
        reader = PublicSources()
        for option, (i, j, _, a, p) in zip(result['options'], pairs, strict=True):
            self.assertEqual((option['family'], option['alternative']), (i, j))
            self.assertEqual(option['family_sha256'], stamp(packet['profiles'][i]))
            self.assertEqual(option['profile_sha256'], stamp(p))
            self.assertTrue(set(option['accepted']) | set(option['unresolved']) <= set(p['known']))
            if option['accepted']:
                self.assertEqual(a['review']['lineage']['status'], 'gap')
                self.assertTrue(option['rawSha256'] and option['positionsSha256'])
            for entry in [*option['unresolved'].values(), *sum(option['accepted'].values(), [])]:
                self.assertTrue(all(type(i) is int and 0 <= i < len(result['refs']) for i in entry['refs']))
        for ref in result['refs']:
            expected = (pathref(ROOT / ref['path'], ref['pointer']) if ref['path'].endswith('.py') else
                        reader.at(ref['path'], ref['pointer'])[1])
            self.assertEqual(expected, ref)
        self.assertTrue(result['otherRoutesUnreviewed'])
        for field in ('paymentAuthority', 'effectCoverage', 'ranking_eligible'):
            self.assertIs(result[field], False)

    def test_older_wizard_prints_have_unaffected_positions_not_missing_entries(self):
        for result, missing in [(self.invention, 'Counterspell'), (self.biomancy, 'Kinetic Jaunt')]:
            candidates = [o for o in result['options'] if o['accepted'] and missing in o['unresolved']]
            self.assertTrue(candidates)
            for row in candidates:
                self.assertEqual(row['accepted']['Ray of Frost'][0]['basis'], 'selected-class-cantrip')
                self.assertEqual(row['accepted']['Mage Armor'][0]['basis'], 'selected-from-typed-spellbook')
                self.assertNotIn(missing, row['accepted'])
                self.assertIn('chosen-missing-from-typed-spellbook', row['unresolved'][missing]['positions'])
        overlaps = [o for o in self.invention['options'] if 'Find Familiar' in o['accepted']]
        self.assertTrue(overlaps)
        self.assertTrue(all('ritual' in o['unresolved']['Find Familiar']['positions'] for o in overlaps))

    def test_documented_fixed_access_is_not_a_free_use_receipt(self):
        for o in self.watcher['options']:
            for spell in ('Divine Smite', 'Find Steed'):
                proof, = o['accepted'][spell]
                self.assertEqual(proof['basis'], 'class-always-prepared')
                self.assertEqual(proof['printedSlotlessRoute'], 'long-rest')
                self.assertTrue(any(self.watcher['refs'][i]['pointer'].startswith('/classFeature/')
                                    for i in proof['refs']))
        for o in self.fiend['options']:
            for spell in ('True Seeing', 'Glibness', 'Forcecage', 'Foresight'):
                proof, = o['accepted'][spell]
                self.assertEqual(proof['basis'], 'selected-mystic-arcanum')
                self.assertEqual(proof['printedSlotlessRoute'], 'long-rest')
            self.assertNotIn('Find Familiar', o['accepted'])
            self.assertIn('Find Familiar', o['unresolved'])

    def test_supplemental_route_not_issued_again(self):
        options = self.missile['options']
        excluded = {n for o in options for n in o['excludedSupplemental']}
        self.assertIn('Shatter', excluded)
        self.assertTrue(all('Shatter' not in o['accepted'] for o in options))
        self.assertTrue(any('Shatter' in o['unresolved'] for o in options))
        self.assertTrue(any('Flawed Reconstruction' in o['unresolved'] for o in options))

    def test_forged_request_or_receipts_fail_closed(self):
        ident = book_exceptions.INVENTION
        for bad in (True, '5', 5.0, -1, 0, 21):
            with self.assertRaises(ValueError):
                audit.review(ident, bad)
        report, packet, raw, _ = self.submitted
        for key, forged in [('family', False), ('alternative', 999), ('profile_sha256', '0' * 64)]:
            wrong = deepcopy(report)
            wrong['profiles'][0]['alternatives'][0][key] = forged
            with self.assertRaisesRegex(ValueError, 'alternative'):
                list(audit._pairs(wrong, packet, ident, 5))
        wrong = deepcopy(packet)
        wrong['profiles'][0]['alternatives'][0]['known'].append('Invented Cantrip')
        with self.assertRaisesRegex(ValueError, 'packet'):
            list(audit._pairs(report, wrong, ident, 5))
        a, p = next((a, p) for _, _, _, a, p in audit._pairs(report, packet, ident, 5)
                    if audit._sheet(a, p, raw)[1])
        wrong = deepcopy(p)
        wrong['publication']['cantrip'].append('Invented Cantrip')
        self.assertIsNone(audit._sheet(a, wrong, raw)[0])
        other_raw = deepcopy(raw)
        for key in audit._sheet(a, p, raw)[2]:
            other_raw[key][1]['book'].append('Counterspell')
        self.assertIsNone(audit._sheet(a, p, other_raw)[0])
        changed = deepcopy(a)
        changed['review']['lineage']['paths'][0]['bookDiagnostic']['rawSha256'] = '0' * 64
        self.assertIsNone(audit._sheet(changed, p, raw)[0])
        self.assertIsNone(sys.gettrace())


if __name__ == '__main__':
    unittest.main()
