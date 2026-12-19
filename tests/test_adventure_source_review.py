"""Joint observer and source comparison. No grant is a payment by itself."""
from copy import deepcopy
import unittest

from strength.adventure import source_census,source_comparison as compare,source_review
from strength.adventure.source_access import stamp


class SourceReassessment(unittest.TestCase):
    def test_different_reasons_for_rebinding_or_refusing_an_opening(self):
        from strength.adventure import book_exceptions, dread_lineage

        def evidence(identity, level):
            p=source_census.one(identity,level,lineage=True)
            self.assertEqual(p['status'],'projected',p.get('error'))
            self.assertTrue(p['alternatives'])
            return [x['review'] for x in p['alternatives']]

        early=evidence('Blood Hunter/Order of the Mutant/BH2022',1)
        self.assertTrue(all(r['sheetBound'] and r['baseOnly']=='base:Blood Hunter/BH2022'
                            and not r['confirmed'] for r in early))
        pack=evidence("Warlord/Chieftain's Presence/KT-CLL",7)
        self.assertTrue(all(r['sheetBound'] and r['packMetadata'] for r in pack))
        hand=evidence(dread_lineage.IDENTITY,6)
        self.assertTrue(all(r['sheetBound'] and r['residualProof'] for r in hand))
        conflicts=[r for r in evidence(book_exceptions.INVENTION,5) if 'Counterspell' in r['bookConflicts']]
        self.assertTrue(conflicts)
        self.assertTrue(all(not r['sheetBound'] and r['bookDiagnostic'] for r in conflicts))
        for row in early+pack+hand+conflicts:
            self.assertFalse(row['paymentAuthority'] or row['effectCoverage'])

    def test_two_histories_same_choice_do_not_double_counts(self):
        identity='Artificer/Forge Adept/ExploringEberron24'
        old=source_census.one(identity,10)
        new=source_census.one(identity,10,lineage=True)
        self.assertEqual(new['status'],'projected',new.get('error'))
        before,after=next(compare.pair_choices(old,new))
        self.assertIn('sheet_data',{g['basis'] for g in before['gaps']})
        review=after['review']
        self.assertEqual(review['lineage'],'bound')
        self.assertEqual(review['investAlternatives'],[False,True])
        self.assertEqual(compare.summarize_choice(before,after)['sheetRecovered'],1)
        self.assertEqual(before['weight'],after['weight'])
        self.assertEqual(before['profile_sha256'],after['profile_sha256'])
        self.assertFalse(review['paymentAuthority'] or review['effectCoverage'])
        for key,value in [('family',-1),('weight',0),('profile_sha256','wrong')]:
            altered=deepcopy(new)
            altered['alternatives'][0][key]=value
            with self.assertRaises(ValueError):
                list(compare.pair_choices(old,altered))
        altered=deepcopy(new)
        altered['alternatives'].append(altered['alternatives'][0])
        with self.assertRaisesRegex(ValueError,'duplicate'):
            list(compare.pair_choices(old,altered))

    def test_unverified_origin_and_unsupported_action_are_distinct(self):
        p=source_review.build('Bard/College of Masks/ValdaPlayerPack2',9)
        self.assertEqual(p['edition'],source_review.EDITION)
        self.assertFalse(p['ranking_eligible'])
        found=[]
        for group in p['profiles']:
            for a in group['alternatives']:
                result=source_review.evidence(a)
                self.assertEqual(result['proofDigest'],stamp(a['review']))
                self.assertFalse(result['paymentAuthority'])
                self.assertTrue(set(result['identifiedKnown'])<=compare.names(a,'known'))
                found.extend(g for g in a['review']['confirmed'] if g['basis']=='evocation-adept-always')
        self.assertTrue(found)
        for grant in found:
            self.assertTrue(all(1<=i<=9 for i in grant['firstLevels']))
            self.assertTrue(grant['sourceRef']['pointer'].startswith('/feat/'))

    def test_refuse_false_clearance_of_missing_sheet(self):
        unresolved=dict(status='partial',occupancy=None,gaps=[dict(basis='sheet_data')])
        fake=dict(status='projected',occupancy=None,gaps=[],review=dict(identifiedKnown=[],sheetBound=False))
        with self.assertRaisesRegex(ValueError,'sealed source'):
            compare.summarize_choice(unresolved,fake)
