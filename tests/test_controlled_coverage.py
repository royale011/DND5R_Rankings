import copy
import unittest

from strength.adventure.controlled_coverage import report_trial, summarize


class ControlSweepTests(unittest.TestCase):
    def fixture(self):
        req = dict(subject='Wizard',mode='joint',variant='reference',seed=7,kit=False)
        rows = []
        for i in range(11):
            for j in range(4):
                outcomes=[dict(option='primary',entry=len(rows),exit=len(rows)+1,status='incomplete',
                               gap='not bound',score=None,observed=None,events=[])]
                rows.append(dict(key=f'T1.control.{i}.{j}',outcomes=outcomes))
        return req, dict(**req,edition='fixture',level=1,registeredKeys=176,score=None,rankEligible=False,receipts=rows)

    def test_continuity_and_complete_registration(self):
        req,d = self.fixture()
        self.assertEqual(len(list(report_trial(d,req,'fixture'))),44)
        invalid = copy.deepcopy(d)
        invalid['receipts'][1]['outcomes'][0]['entry']=0
        with self.assertRaisesRegex(ValueError,'continuous'):
            list(report_trial(invalid,req,'fixture'))
        d['receipts'].pop()
        with self.assertRaisesRegex(ValueError,'coordinates'):
            list(report_trial(d,req,'fixture'))

    def test_unmeasured_is_not_a_failed_delivery(self):
        req,d = self.fixture()
        d['receipts'][0]['outcomes'][0].update(status='not-delivered',observed=False)
        with self.assertRaisesRegex(ValueError,'gap'):
            list(report_trial(d,req,'fixture'))
        d['receipts'][0]['outcomes'][0].update(status='incomplete',observed=None)
        rows=[[*key,status,n,obs] for key,status,n,obs in report_trial(d,req,'fixture')]
        responses=[dict(request=req,rows=rows)]
        with self.assertRaisesRegex(ValueError,'paired'):
            list(summarize(responses,[7]))
        responses.append(dict(request=dict(req,variant='structural'),rows=rows))
        with self.assertRaisesRegex(ValueError,'paired'):
            list(summarize(responses,[7]))
        responses.extend([dict(request=dict(r['request'],kit=True),rows=rows) for r in responses])
        totals=list(summarize(responses,[7]))
        self.assertEqual(len(totals),176)
        self.assertTrue(all(row[-8:]==(0,0,1,0,0,0,1,0) for row in totals))
        with self.assertRaisesRegex(ValueError,'duplicate trial'):
            list(summarize(responses*2,[7,8]))
        with self.assertRaisesRegex(ValueError,'unexpected variant or seed'):
            list(summarize(responses,[8]))
        with self.assertRaisesRegex(ValueError,'distinct seeds'):
            list(summarize(responses,[7,7]))

    def test_repeated_care_retains_patients_without_implying_a_delivery(self):
        req,run = self.fixture()
        pair = [dict(id=name,hp=1,maxHp=8) for name in ('A','B')]
        row = run['receipts'][7]['outcomes'][0]
        row['observed'] = [copy.deepcopy(pair) for _ in range(3)]
        self.assertEqual(list(report_trial(run,req,'fixture'))[7][1:],('incomplete',0,'measurement'))
        row['observed'][1][0]['id']='C'
        with self.assertRaisesRegex(ValueError,'invalid repeated care'):
            list(report_trial(run,req,'fixture'))
