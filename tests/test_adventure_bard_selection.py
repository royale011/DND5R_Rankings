"""Whole-history candidates and real source transactions, never frequencies."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure import bard_selection as selection, bard_growth, inputs
from strength.adventure.live_pilot import ROOT, tree


class BardSelection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = selection.catalogue()['candidates']
        cls.results = {r['id']: selection.certify(r['id'],20,allowed_books=r['requiredBooks']) for r in cls.rows}

    def test_complete_histories_same_prefix_and_printed_budgets(self):
        prefix = selection.request('low_coverage',9)
        for row in self.rows:
            self.assertEqual(selection.request(row['id'],9),prefix)
            child = self.results[row['id']]['result']['sourcePacket']
            self.assertEqual([len(r['after']) for r in child['journal']],bard_growth.PREPARED)
            for level in (12,14,16):
                self.assertEqual(child['journal'][level-1]['newAllowance'],0)
                self.assertLessEqual(len(child['journal'][level-1]['replaced']),1)
            self.assertEqual(len(child['ordinaryPrepared']),22)
            self.assertIsNone(row['probability'])
            self.assertFalse(self.results[row['id']]['conditionsExecutionBound'])

    def test_low_and_high_choices_compete_for_actual_opportunities(self):
        def first(identity,name):
            child=self.results[identity]['result']['sourcePacket']
            return next((r['bardLevel'] for r in child['journal'] if name+'|XPHB' in r['after']),None)
        self.assertEqual((first('low_coverage','Wall of Force'),first('control_shared_support','Wall of Force')),(11,10))
        self.assertEqual((first('low_coverage','Mass Suggestion'),first('control_shared_support','Mass Suggestion')),(16,11))
        self.assertEqual((first('low_coverage','Forcecage'),first('control_shared_support','Forcecage')),(19,13))
        self.assertIsNone(first('control_shared_support','Prayer of Healing'))
        low=self.results['low_coverage']['result']['sourcePacket']['journal'][9]
        self.assertEqual([x['rank'] for x in low['added']]+[x['chosen']['rank'] for x in low['replaced']],[2,1])

    def test_existing_grants_and_original_costs_not_replaced_by_free_background_or_feat(self):
        for identity,row in self.results.items():
            old=row['original'];new=row['result']['sourcePacket'];profile=new['profile']
            for key,value in old['profile'].items():
                if key not in ('known','releasable','taskPermissions'):
                    self.assertEqual(profile[key],list(value) if key=='slots' else value,(identity,key))
            self.assertEqual(new['familyWeight'],old['familyWeight'])
            self.assertEqual(row['result']['access']['featureEvidence'],old['access']['featureEvidence'])
        feat=self.results['adept_at8_coverage']
        access=feat['original']['access']
        grants=selection.verified_feat_grants(access,20)
        self.assertEqual(len(grants),5)
        self.assertTrue(all(e['featAt']==8 and e['featAtAlternatives']==[8] for e in grants))
        self.assertEqual(len(access['featureEvidence']),7)
        with self.assertRaisesRegex(selection.CandidateGap,'Words of Creation'):
            selection.verified_feat_grants(access,19)
        no_words={k:e for k,e in access['featureEvidence'].items() if 'featAt' in e}
        with self.assertRaisesRegex(selection.CandidateGap,'missing Words of Creation'):
            selection.verified_feat_grants({**access,'featureEvidence':no_words},20)
        self.assertNotIn('Wall of Force',feat['result']['sourcePacket']['ordinaryPrepared'])
        self.assertIn('Wall of Force',feat['result']['access']['planner']['alwaysPrepared'])
        self.assertEqual(feat['result']['access']['occupancy']['confirmedVacancies'],0)
        self.assertNotEqual(feat['original']['profile']['stat'],self.results['low_coverage']['original']['profile']['stat'])

    def test_dates_and_admitted_books_are_separate_from_population_or_table_permission(self):
        for kwargs in ({'allowed_books':['XPHB']},{'allowed_books':None},{'allowed_books':['XPHB','AU'],'as_of':'2026-08-26'}):
            with self.assertRaises(selection.CandidateGap):selection.certify('adept_at8_coverage',10,**kwargs)
        with self.assertRaisesRegex(selection.CandidateGap,'earlier source access'):
            selection.certify('low_coverage',10,allowed_books=['XPHB'],as_of='2024-09-03')
        for level in (0,21,True,10.0):
            with self.assertRaises(ValueError):selection.request('low_coverage',level)
        self.assertEqual(selection.exact_pick('adept_at8_coverage',7),'Bard:7:0:0:0:0')
        self.assertEqual(selection.exact_pick('adept_at8_coverage',8),'Bard:8:0:0:2:0')

    def test_joint_wish_lists_cannot_exceed_an_event_or_replace_an_independent_grant(self):
        base=bard_growth.select_base(inputs.produce('Bard',20),0,0)
        bad=selection.request('low_coverage',20)
        bad['growth'][9]['add'].append('Counterspell|XPHB')
        with self.assertRaisesRegex(ValueError,'exactly 1'):base(**bad)
        bad=selection.request('low_coverage',20);bad['growth'][11]['add']=['Misty Step|XPHB']
        with self.assertRaisesRegex(ValueError,'exactly 0'):base(**bad)
        feat=bard_growth.select_base(inputs.produce('Bard',20),2,0)
        bad=selection.request('adept_at8_coverage',20);bad['growth'][9]['replace'][0]['remove']='Shatter|XPHB'
        with self.assertRaisesRegex(ValueError,'previously paid ordinary'):feat(**bad)
        bad=selection.request('low_coverage',20);bad['growth'][8]['add'][0]='Shield|XPHB'
        with self.assertRaisesRegex(ValueError,'Magical Secrets'):base(**bad)

    def test_source_and_community_evidence_do_not_claim_empirical_whole_builds(self):
        evidence=selection.verify_sources()
        self.assertEqual(len(evidence['pins']),46);self.assertEqual(len(evidence['spells']),39)
        self.assertEqual(evidence['spells']['Forcecage|XPHB']['components']['m']['cost'],150000)
        self.assertTrue(evidence['spells']['Forcecage|XPHB']['components']['m']['consume'])
        community=json.loads((selection.HERE/'community-evidence.json').read_text())
        self.assertEqual(len(community['sources']),5)
        for source in community['sources']:
            self.assertIsNone(source['populationProbability']);self.assertFalse(source['wholeCandidateSuppliedBySource'])
            self.assertEqual(source['accessedOn'],'2026-12-11')

    def test_three_actual_cold_initial_branches_and_source_io(self):
        for row in self.rows:
            with self.subTest(candidate=row['id']),tempfile.TemporaryDirectory() as work:
                levels=(8,9,10,12,20) if row['family']=='evocation-adept-at8' else (9,10,12,20)
                out=selection.build(work,row['id'],levels,allowed_books=row['requiredBooks']);before=tree(out)
                subprocess.run(['node','tests/adventure_bard_selection.mjs',str(out),row['id']],cwd=ROOT,check=True,timeout=120)
                self.assertEqual(tree(out),before)


if __name__=='__main__':unittest.main()
