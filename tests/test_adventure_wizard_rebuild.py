"""Regression tests on the actual book producer, including its previous conflicts."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from strength.adventure import book_exceptions as ids, inputs
from strength.adventure import wizard_course as course, wizard_rebuild as new, wizard_replay as replay


class WizardCourse(unittest.TestCase):
    def test_all_archive_keys_and_separate_investment_histories(self):
        with tempfile.TemporaryDirectory() as tmp:
            report=new.review(Path(tmp)/'first')
            self.assertEqual(report['oldConflictsReplayed'],133)
            self.assertEqual(report['unresolvedOrdinaryBookConflicts'],0)
            self.assertFalse(report['rankingEligible'])
            self.assertEqual(sum(g['decisions'] for g in report['groups'].values()),992)
            for name,count in ((ids.INVENTION,127),(ids.BIOMANCY,2),(ids.MISSILES,4)):
                self.assertEqual(report['groups'][name+'@same']['conflictedParents'],count)
            with self.assertRaisesRegex(ValueError,'fresh'):
                new.review(Path(tmp)/'first')

    def test_prior_acquisition_never_changes_to_meet_a_later_preference(self):
        with inputs.full_vocabulary() as modules:
            for k in ids.PRINTS:
                compiler=course.Course(k,False,modules)
                for sheet in compiler.recon.SHEETS:
                    result=compiler.journal(sheet,True,20)
                    for n in range(1,20):
                        old=compiler.journal(sheet,True,n)
                        self.assertEqual(old['rows'],result['rows'][:n])
                        self.assertEqual(len(old['acquired']),6+2*(n-1))
                    if sheet=='侦察卡':
                        self.assertEqual(result['acquired']['Silvery Barbs'],2)
                        self.assertNotIn('Feather Fall',result['acquired'])
                    if k==ids.INVENTION:
                        self.assertEqual(result['investments'],[])
                    else:
                        self.assertNotIn('Misty Step',result['acquired'])
                        self.assertNotIn('Teleportation Circle',result['acquired'])
                        self.assertEqual([result['acquired'][spell] for spell in result['investments']],[3,9])
                        self.assertEqual(result['acquired']['Magic Missile'],1)
                    if k==ids.BIOMANCY:
                        self.assertNotIn('Acid Rain',result['acquired'])
                        self.assertIn('Haste',result['acquired'])
                with self.assertRaises(ValueError):
                    compiler.journal('arbitrary',False,3)
                invalid=deepcopy(result['rows'])
                invalid[4][0]['spell']=invalid[0][0]['spell']
                ranks={n:s['rank'] for n,s in compiler.records.items()}
                with self.assertRaisesRegex(ValueError,'duplicate'):
                    course.verify_journal(invalid,compiler.slots,ranks)
                invalid=deepcopy(result['rows'])
                invalid[1][0]['spell']='Wish'
                with self.assertRaisesRegex(ValueError,'rank at acquisition'):
                    course.verify_journal(invalid,compiler.slots,ranks)

    def test_grants_do_not_mint_empty_slots(self):
        with inputs.full_vocabulary() as modules:
            for key in ids.PRINTS:
                c=course.Course(key,False,modules)
                for level in (3,5,18,20):
                    for record in new.rebuild(c,level,window=3,stock=2):
                        r=record['selection']
                        self.assertEqual(r['capacity'],len(r['choices']))
                        self.assertEqual(set(r['longBook']),set(r['book']))
                        self.assertEqual(r['shortBook'],r['book'] if level>=5 else [])
                        self.assertFalse(set(r['always']).intersection(r['choices']))
                        self.assertEqual(len(r['mastery']),2 if level>=18 else 0)
                        self.assertEqual(len(r['signature']),2 if level>=20 else 0)
                        self.assertTrue(set(r['mastery']+r['signature'])<=set(r['book']))
                        if key==ids.INVENTION and level==5 and not r['featAt']:
                            self.assertFalse(r['always'])
                            self.assertNotIn('Counterspell',r['book'])
                        if key==ids.MISSILES:
                            gift=r['gifts']['Magic Missile']
                            self.assertTrue(gift['alreadyAcquired'])
                            self.assertFalse(gift['alwaysPrepared'])
                            self.assertEqual(gift['shortRestRecovery'],1)
                            self.assertEqual(gift['freeUses'],max(1,record['profile']['stat'][3]))
                            if level<18:
                                self.assertNotIn('Magic Missile',r['always'])

    def test_exact_selected_coordinates_and_tampering(self):
        row=new.selection(ids.BIOMANCY,5,1)
        self.assertEqual(new.digest(new.verify(json.loads(json.dumps(row)))),new.digest(row))
        for field in ('level','identity','weight'):
            altered=deepcopy(row)
            altered['parent'][field]='forged' if field!='level' else 6
            with self.assertRaises(ValueError):
                new.verify(altered)
        altered=deepcopy(row)
        altered['selection']['longBook'].append('Kinetic Jaunt')
        with self.assertRaises(ValueError):
            new.verify(altered)
        with self.assertRaises(ValueError):
            new.selection(ids.BIOMANCY,5,1,related=True)

    def test_same_live_wizards_pay_only_for_prepared_spells(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder,roles,rows,table=replay.run(Path(tmp)/'receiving',7)
            self.assertEqual(len(rows),78)
            self.assertEqual(len(roles),12)
            for r,m in zip(rows,table,strict=True):
                sel=roles.get(r['pick'])
                if not sel:
                    continue
                self.assertEqual(m['tripSlots'],int(m['mistyStepInBook']))
                self.assertTrue(r['continuity']['sameActorAndIO'])
                if m['condition'] in ('early-long','early-short'):
                    self.assertEqual(m['added'],'Detect Magic')
                    self.assertEqual(m['detectSlots'],2)
                    self.assertTrue(m['completedRest'])
                else:
                    self.assertEqual((m['changes'],m['detectSlots']),(0,0))
            sample=next(r for r in rows if r['pick'] in roles and r['condition']=='early-long')
            for what in ('book','source','slots'):
                r=deepcopy(sample)
                if what=='book':
                    r['initial']['access']['wizardBook'].remove('Detect Magic')
                if what=='source':
                    r['continuity']['selection']='wrong'
                if what=='slots':
                    next(e for e in r['events'] if e['kind']=='cast')['slotsAfter'][0]+=1
                with self.assertRaises(ValueError):
                    replay.check_result(r,roles[r['pick']])
