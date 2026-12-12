"""Integration against source-built Actor instances; no ranking assertions."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
SPELL='Speak with Dead'

class LivePilotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='dnd-live-test-')
        cls.addClassCleanup(cls.temp.cleanup)
        cls.pointer=ROOT/'data/strength/current.json'
        cls.original=cls.pointer.read_bytes()
        env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','DND5R_SOURCE_ONLY_ROSTER':'1'}
        out=subprocess.check_output([sys.executable,'-m','strength.adventure.live_pilot','--work',cls.temp.name],cwd=ROOT,env=env,text=True)
        cls.bundle=Path(out.strip().splitlines()[-1]);cls.cases={}
        cls.manifest=json.loads((cls.bundle/'manifest.json').read_bytes())
        assert hashlib.sha256((cls.bundle/'manifest.json').read_bytes()).hexdigest()==cls.bundle.name
        for path in cls.bundle.rglob('function-engine.json'):
            inner=json.loads(path.read_bytes())
            assert all(hashlib.sha256((path.parent/name).read_bytes()).hexdigest()==value for name,value in inner.items())

    @classmethod
    def tearDownClass(cls):
        assert cls.pointer.read_bytes()==cls.original
        for p,h in cls.manifest.items():assert hashlib.sha256((cls.bundle/p).read_bytes()).hexdigest()==h

    def fresh(self,**args):
        return json.loads(subprocess.check_output(['node','adventure/live_pilot.mjs',json.dumps({'seed':3,**args})],cwd=self.bundle))

    def case(self,**args):
        key=json.dumps(args,sort_keys=True)
        if key not in self.cases:self.cases[key]=self.fresh(**args)
        return self.cases[key]

    def payments(self,r):
        return [e for e in r['events'] if e['type']=='payment' and e['accepted'] and e['payment']['cost'].get('spell')==SPELL]

    def test_actual_actor_pays_after_legal_preparation_and_hands_over(self):
        r=self.case();p=r['preparation'];c=r['checks'][0]
        self.assertEqual(c['total'],max(c['floor'],*c['rolls'])+r['initial']['actors']['Rogue']['state']['mod']['Investigation'])
        self.assertGreaterEqual(c['total'],12)
        self.assertTrue(any(f['predicate']=='corpseLocation' for f in r['received']))
        self.assertEqual(p['chosen'],[SPELL]);self.assertEqual(len(p['dropped']),1)
        self.assertIn(p['dropped'][0],p['ordinaryBefore'])
        self.assertEqual(len(p['ordinaryAfter']),len(p['ordinaryBefore']))
        self.assertLessEqual(set(p['ordinaryAfter']),set(p['pool']))
        rest,=[e for e in r['events'] if e['type']=='rest-recovery'];self.assertEqual(rest['elapsed'],28800)
        self.assertEqual(rest['before']['Cleric']['state']['prepared'],rest['after']['Cleric']['state']['prepared'])
        paid,=self.payments(r);self.assertEqual(paid['payment']['path'],'slot:3')
        self.assertEqual(paid['before']['Cleric']['state']['slots'][2]-paid['after']['Cleric']['state']['slots'][2],1)
        event,=[e for e in r['events'] if e['delivered']]
        self.assertEqual((event['adapterId'],event['delivered']),('handoff',['dispatch']))
        self.assertTrue(r['end']['handoff']);self.assertLess(r['end']['at'],r['assumptions']['deadline'])

    def test_hidden_change_does_not_grant_future_knowledge_and_replay_is_exact(self):
        a=self.case();b=self.case(changed=True)
        self.assertEqual(a,self.fresh());self.assertEqual(a['initial'],b['initial'])
        self.assertEqual(a['end']['facts'],b['end']['facts']);self.assertEqual(len(self.payments(b)),1)
        self.assertFalse(b['end']['handoff'])
        self.assertEqual(a['end']['actors']['Cleric']['state']['slots'],b['end']['actors']['Cleric']['state']['slots'])

    def test_incomplete_rest_has_no_daily_swap(self):
        for rest in ('none','incomplete'):
            with self.subTest(rest=rest):
                r=self.case(rest=rest)
                self.assertTrue(r['received']);self.assertIsNone(r['preparation']);self.assertIsNone(r['restEvent'])
                self.assertNotIn(SPELL,r['end']['actors']['Cleric']['state']['prepared'])
                self.assertFalse(self.payments(r));self.assertFalse(r['end']['handoff'])
                applied=[e['event'] for e in r['restHistory'] if e['type']=='recovery-applied']
                self.assertEqual([e['kind'] for e in applied],['short-rest'] if rest=='incomplete' else [])

    def test_search_discovers_execution_and_replans_after_real_failed_scouting(self):
        r=self.case(seed=0,controller='search',nodeBudget=1500)
        self.assertTrue(r['end']['handoff'])
        self.assertGreater(len(r['checks']),1)
        self.assertEqual(r['search']['decisions'][0]['actionId'],'rogue:site')
        self.assertEqual(r['search']['decisions'][-1]['actionId'],'cleric:handoff')
        self.assertFalse(r['search']['truncated'])
        self.assertEqual(len(self.payments(r)),1)

    def test_absent_answer_is_learned_only_after_paying_and_asking(self):
        ordinary=self.case(controller='search')
        unknown=self.case(controller='search',witnessKnowsWord=False)
        prefix=unknown['search']['decisions'][:-1]
        self.assertEqual(prefix[-1]['actionId'],'cleric:question')
        self.assertEqual(prefix,ordinary['search']['decisions'][:len(prefix)])
        self.assertEqual(unknown['receipts'][-1]['result']['status'],'no-answer')
        self.assertEqual(len(self.payments(unknown)),1)
        self.assertEqual(unknown['end']['actors']['Cleric']['state']['slots'][2],1)
        self.assertFalse(unknown['end']['handoff'])

    def test_search_cost_can_outlast_physical_evidence(self):
        once=self.case(controller='search',seed=0,clueExpiresAt=73)
        self.assertEqual([c['at'] for c in once['checks']],[72])
        self.assertFalse(once['end']['handoff'])
        self.assertFalse(self.payments(once))
        same=self.case(controller='search',clueExpiresAt=72)
        self.assertFalse(same['checks'])
        early=self.case(controller='search',clueExpiresAt=73)
        self.assertTrue(early['end']['handoff'])
        self.assertGreater(early['end']['at'],73)

    def test_search_cannot_read_hidden_variant_or_equip_before_communicated_clue(self):
        a=self.case(controller='search',nodeBudget=1500)
        b=self.case(controller='search',nodeBudget=1500,changed=True)
        ad=a['search']['decisions'];bd=b['search']['decisions']
        cutoff=next(i for i,x in enumerate(ad) if x['actionId']=='cleric:word')+1
        self.assertEqual(ad[:cutoff],bd[:cutoff])
        self.assertTrue(a['end']['handoff']);self.assertFalse(b['end']['handoff'])
        ids=[x['actionId'] for x in ad]
        self.assertLess(ids.index('rogue:report'),ids.index('cleric:prepare'))
        c=self.case(controller='search',nodeBudget=1500,checkDC=16)
        self.assertEqual(ad[:2],c['search']['decisions'][:2])
        self.assertEqual(a['search']['prior'],c['search']['prior'])

    def test_failed_scouting_or_blocked_report_creates_no_clue(self):
        for args in ({'seed':0},{'report':'remote'}):
            with self.subTest(**args):
                r=self.case(**args);self.assertFalse(r['received']);self.assertFalse(r['end']['handoff'])
                self.assertIn(SPELL,r['preparation']['pool']);self.assertFalse(r['preparation']['chosen'])
                self.assertFalse(self.payments(r))

    def test_actual_depleted_actor_cannot_cast_prepared_spell(self):
        f=self.case(boundary='depleted-fork')['fork']
        self.assertIn(SPELL,f['start']['state']['prepared']);self.assertFalse(any(f['start']['state']['slots']))
        self.assertFalse(f['paths']);self.assertFalse(f['accepted']);self.assertEqual(f['start'],f['end'])

if __name__=='__main__':unittest.main()
