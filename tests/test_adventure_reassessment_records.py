"""Check public receipts without reclassifying historical observations as scores."""
from collections import Counter
from copy import deepcopy
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure import steading_reassessment as steading

ROOT=Path(__file__).resolve().parents[1]/'docs/work-notes/adventure-policy-evidence/reassessment-20261212'


def read(name):
    return json.loads((ROOT/(name+'.json')).read_bytes())


class ReassessmentRecords(unittest.TestCase):
    def table(self,name,digest):
        path=ROOT/(name+'.csv')
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),digest)
        with path.open(encoding='utf-8',newline='') as f:
            return list(csv.DictReader(f))

    def test_witnessed_interception_and_unresolved_map_remain_distinct(self):
        data=read('steading')
        self.assertIs(data['rankEligible'],False)
        values={}
        for row in data['cases']:
            self.assertEqual(steading.audit(row),row['bound'])
            setting=row['settings']
            values[setting['access'],setting['variant']]=row['bound']['fixtureResult']
            if row['receipt']:
                corrupt=deepcopy(row)
                corrupt['recorded']=[r for r in corrupt['recorded'] if r['field']!='locator-target']
                with self.assertRaisesRegex(ValueError,'recipient'):
                    steading.audit(corrupt)
                corrupt=deepcopy(row)
                corrupt['receipt']=None
                with self.assertRaisesRegex(ValueError,'unwitnessed locator'):
                    steading.audit(corrupt)
            else:
                self.assertIsNone(row['assessed']['value'])
                self.assertEqual(row['bound']['pending'],'1/10')
                for change in ({'authorized':['d33-rift-map','guide']},{'changes':[['take']]},
                               {'holder':'wizard'},{'point':None},{'opened':True},{'alive':False}):
                    altered=deepcopy(row)
                    altered['atClose'].update(change)
                    self.assertIsNone(steading.audit(altered)['fixtureResult'])
                self.assertFalse(steading.unopened_map({**row,'at':row['limit']-1}))
                self.assertFalse(steading.unopened_map({**row,'material':['lost sight']}))
            corrupt=deepcopy(row)
            corrupt['assessed']['parts'][0]['value']=0
            with self.assertRaisesRegex(ValueError,'interception value'):
                steading.audit(corrupt)
            corrupt=deepcopy(row)
            corrupt['recorded'][0]['at']=row['limit']+1
            with self.assertRaisesRegex(ValueError,'late'):
                steading.audit(corrupt)
        self.assertEqual(values,{('hand','default'):'1',('hand','split'):'11/20',
                                 ('foot','default'):'9/10',('foot','split'):'9/20'})

    def test_same_seed_and_missing_outcomes(self):
        r=read('controls')
        self.assertIs(r['rankingEligible'],False)
        self.assertTrue(r['baselineReproduced'])
        old=json.loads((ROOT.parent/'controlled-conditions-20261212.json').read_bytes())
        self.assertEqual(old['traceSeries'],r['traceSeries']['before'])
        for phase in ('before','after'):
            self.assertEqual(sum(r['observations'][phase].values()),r['cells']*len(r['seeds']))
        totals=Counter()
        for row in self.table('paired',r['table']):
            n=int(row['total'])
            self.assertEqual(n,len(r['seeds']))
            self.assertEqual(n,sum(int(row[k]) for k in
                                 ('performed','no-route','no-opportunity','unimplemented','interrupted')))
            self.assertEqual(n,int(row['paired'])+int(row['missing_before'])+
                             int(row['missing_after'])+int(row['missing_both']))
            self.assertEqual(int(row['paired']),sum(int(row[k]) for k in
                                                     ('gains','losses','both_yes','both_no')))
            for phase in ('before','after'):
                missing=int(row['missing_'+phase])+int(row['missing_both'])
                self.assertEqual(n,int(row[phase+'_yes'])+int(row[phase+'_no'])+missing)
                totals[phase]+=missing
        for phase in totals:
            self.assertEqual(totals[phase],r['observations'][phase]['unobserved'])
        self.assertEqual(totals['before']-totals['after'],r['changes']['newlyObserved'])
        replay=read('replay')
        self.assertIs(replay['rankingEligible'],False)
        self.assertEqual(replay['edition'],r['editions']['after'])
        self.assertEqual(sum(c['cells'] for c in replay['cases']),1984)

    def test_deadline_comparison_is_an_observation(self):
        report=read('missions')
        self.assertIs(report['rankingEligible'],False)
        rows=self.table('courier',report['tables']['courier'])
        self.assertEqual(len({(r['identity'],r['level']) for r in rows}),report['couriers'])
        self.assertEqual(len({r['identity'] for r in rows}),29)
        sums=Counter()
        for r in rows:
            self.assertEqual(int(r['aware'])-int(r['short']),int(r['gained'])-int(r['lost']))
            for key in ('normal','short','aware','trials'):
                sums[key]+=int(r[key])
        self.assertEqual(dict(sums),dict(normal=1048,short=784,aware=968,trials=1392))
        rows=self.table('relay',report['tables']['relay'])
        self.assertEqual(len(rows),report['relayConditions'])
        self.assertEqual(sum(r['arm']=='baseline' for r in rows),264)
        self.assertEqual(sum(r['changes']!='0' for r in rows
                             if r['arm']=='baseline' and r['condition']=='blind-long'),0)

    def test_sources_are_not_actions(self):
        r=read('source-comparison')
        v=read('verified-sources')
        roster=read('roster')
        self.assertIs(r['rankingEligible'],False)
        self.assertIs(v['allEffectsCovered'],False)
        self.assertIs(roster['ranking_eligible'],False)
        self.assertEqual(v['planSha256'],roster['proof']['plan_sha256'])
        self.assertEqual(r['orderedInputs'][1],v['orderedCaseDigests'])
        rows=self.table('identities',r['table'])
        self.assertEqual(len({row['identity'] for row in rows}),roster['cold_admitted_count'])
        self.assertEqual(roster['formal_count'],len(rows)+len(roster['formal_only']))
        self.assertTrue(all(x.startswith('build:') for x in roster['formal_only']))
        self.assertEqual({r['identity'] for r in rows if int(r['sheetMissingAfter'])},
                         {'Wizard/School of Invention (UA)/UAThreeSubclasses',
                          'Wizard/Magic Missile Mage/ValdaPlayerPack2',
                          'Wizard/School of Biomancy/HelianasGuidetoMonsterHunting'})
        for key,total in r['totals'].items():
            self.assertEqual(sum(int(row[key]) for row in rows),total)
        self.assertEqual(r['totals']['sheetLost'],0)
        self.assertEqual(r['totals']['sheetMissingAfter'],133)
        issues=self.table('book-conflicts',r['bookTable'])
        self.assertTrue(all(x['diagnostic']=='producer-gap' for x in issues))
        keys={(x['identity'],x['level'],x['family'],x['alternative']) for x in issues}
        self.assertEqual(len(keys),len(issues))
        self.assertEqual(len(issues),r['totals']['bookConflicts'])
        seen=Counter((x['identity'],s) for x in issues for s in x['missing'].split('|'))
        self.assertEqual(seen,{(q['identity'],q['spell']):q['profiles'] for q in r['bookQuestions']})

    def test_witness_history_is_an_explicit_condition(self):
        from strength.adventure import intervention_study as study
        from strength.adventure import controlled_recheck
        saved=read('intervention')
        self.assertFalse(saved['rankEligible'])
        self.assertEqual(saved['plan']['parent'],read('controls')['editions']['after'])
        self.assertEqual(saved['paired'],read('controls')['attempts']['6.1']['unimplemented'])
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            with self.assertRaisesRegex(ValueError,'not the recorded'):
                study.build(folder/'unreviewed',folder)
            parent=controlled_recheck.build(folder)
            child=study.build(parent,folder)
            seed=saved['plan']['seeds'][0]
            raw=subprocess.check_output(['node','--v8-pool-size=1',str(study.WORKER),
                                         str(parent),str(child),json.dumps([seed])],timeout=300)
            rows=json.loads(raw)
            self.assertEqual(len(rows),6)
            for row in rows:
                self.assertEqual(row['seed'],seed)
                self.assertEqual(row['unrecorded']['attempt'],'unimplemented')
                self.assertEqual(row['spent']['attempt'],'no-route')
                self.assertIsNone(row['spent']['delivered'])
                self.assertEqual(row['unusedDash']['paid'],1)
                self.assertEqual(row['unusedDash']['delivered'],row['variant']=='reference')
                if row['mode']=='joint' and row['variant']=='reference':
                    self.assertEqual(row['unused']['attempt'],'no-opportunity')
                    self.assertEqual(row['unused']['paid'],0)
                    self.assertGreater(row['unusedDash']['dashes'],0)
