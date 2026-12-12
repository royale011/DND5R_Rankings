"""Cold end-to-end matrix, independent public source pins and role boundaries."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from strength.adventure import field_edition, spell_day as day


def cli(work, *args):
    return json.loads(subprocess.check_output([sys.executable, '-B', '-m', 'strength.adventure.spell_day',
                                              '--work', str(work), *args], cwd=day.ROOT, timeout=360))


class SpellDayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.work = Path(tmp.name)
        cls.data = cli(cls.work)
        cls.rows = {(r['subject'], r['level'], r['condition']): r for r in cls.data['rows']}

    def test_matrix_and_raw_inputs(self):
        self.assertEqual(set(self.rows), {(s,l,c) for s in day.SUBJECTS for l in day.LEVELS for c in day.CONDITIONS})
        self.assertEqual(len(self.data['rows']), 264)
        self.assertFalse(self.data['rankingEligible'])
        for (subject, level, _), row in self.rows.items():
            self.assertEqual(row['pick'], day.pick(subject, level))
            self.assertEqual(row['roster']['witness'], day.pick('Rogue', level))
            self.assertTrue(row['continuity']['sameActorAndIO'])
            self.assertTrue(row['unknowns'])
            actor = self.data['actors'][row['pick']]
            self.assertEqual(actor['pointer'], '/profiles/0/alternatives/0')
            self.assertEqual(actor['tables']['slots'], row['initial']['states']['operator']['slots'])
            self.assertEqual(row['initial'], self.rows[subject,level,'early-long']['initial'])
        for key in ('parentEdition','fieldEdition'):
            for address in {r[key] for r in self.rows.values()}:
                field_edition.verify(self.work/address)

    def test_blocked_report_and_failed_check(self):
        for s in day.SUBJECTS:
            r=self.rows[s,7,'missed-long']
            study,report=[e for e in r['events'] if e['kind'] in ('investigate','report')]
            self.assertEqual(study['status'],'resolved')
            self.assertEqual(report['received'],'rejected')
            self.assertEqual(report['cost'][0]['actor'],'witness')
            self.assertEqual(report['at']-report['start'],6)
            self.assertEqual(r['window']['known'],[])
            self.assertEqual(r['window']['added'],[])
        r=self.rows['Cleric',17,'failed-study']
        check=next(e for e in r['events'] if e['kind']=='check')
        self.assertLess(check['total'],check['dc'])
        self.assertFalse(any(e['kind']=='report' for e in r['events']))
        self.assertEqual(r['window']['known'],[])

    def test_receipt_book_and_rest_limits(self):
        for level in day.LEVELS:
            short=self.rows['Wizard',level,'early-short']
            report=next(e for e in short['events'] if e['kind']=='report')
            self.assertEqual(report['received'],'received')
            self.assertLessEqual(report['at'],short['window']['start'])
            self.assertEqual(short['window']['event']['recoveryEvidence']['method'],'Actor.rest')
            self.assertEqual(short['window']['end']-short['window']['start'],3600)
            self.assertEqual(short['window']['added'],['Detect Magic'] if level>=5 else [])
            self.assertTrue(set(short['window']['added'])<=set(short['initial']['access']['wizardBook']))
        for c in ('blind-long','missed-long','failed-study','interrupted'):
            self.assertEqual(self.rows['Wizard',7,c]['window']['added'],[])
        broken=self.rows['Wizard',7,'interrupted']['window']
        self.assertTrue(broken['known'])
        self.assertIsNone(broken['event'])
        self.assertEqual(broken['after']['operator']['hp'],broken['before']['operator']['hp']-1)
        self.assertEqual(broken['end']-broken['start'],1800)

    def test_pact_payment_and_short_rest_not_spell_learning(self):
        row=self.rows['Warlock',7,'early-short']
        cast=next(e for e in row['events'] if e['kind']=='cast')
        self.assertEqual((cast['spell'],cast['rule']['name'],cast['rank']),('Misty Step','Pact Magic',4))
        self.assertEqual(cast['slotsAfter'][3],cast['slotsBefore'][3]-1)
        self.assertEqual(cast['destination'],'camp')
        self.assertEqual(row['window']['before']['operator']['slots'],cast['slotsAfter'])
        self.assertEqual(row['window']['after']['operator']['slots'],cast['slotsBefore'])
        self.assertEqual(row['window']['added'],[])
        self.assertEqual(self.rows['Warlock',7,'interrupted']['final']['operator']['slots'],cast['slotsAfter'])

    def test_field_stock_and_follow_up(self):
        for c in ('blind-long','early-long'):
            r=self.rows['Paladin',3,c]
            self.assertTrue(all(v['holder'] is None and v['zone']=='vault' for v in r['initial']['vials']))
            paid=[e for e in r['inventoryHistory'] if e['kind']=='quantity-expended']
            self.assertEqual([(e['itemId'],e['before'],e['after']) for e in paid],[('vial-1',1,0),('vial-2',1,0)])
            [care]=[e for e in r['events'] if e['kind']=='field' and e['phase']=='after-load-2']
            self.assertEqual(care['payments'][0]['spell'],'Cure Wounds')
            self.assertGreater(care['effects'][0]['after'],care['effects'][0]['before'])
            self.assertEqual(care['slotsAfter'][0],care['slotsBefore'][0]-1)
            self.assertEqual(r['final']['witness']['hp'],care['effects'][0]['after'])
        early=self.rows['Paladin',3,'early-long']
        self.assertEqual(early['window']['dropped'],['Shield of Faith'])
        self.assertTrue(early['stations'][1]['reused'])
        self.assertFalse(early['stations'][2]['reused'])
        self.assertEqual(early['stations'][2]['choice'],'sling')
        last=self.rows['Paladin',3,'blind-long']['stations'][2]
        self.assertEqual(last['hpAfterHandling'],last['hpBeforeHandling']-3)
        # Extra genuine briefing actions have different serials. Compare the
        # paid state, decisions and effects, not their lifetime-local handles.
        for blind,early in zip(self.rows['Artificer',3,'blind-long']['stations'],
                              self.rows['Artificer',3,'early-long']['stations'], strict=True):
            for k in ('from','choice','receivedOrder','reused','pennant','hpAfterHandling','to','start','end'):
                self.assertEqual(blind[k],early[k])

    def test_replay_and_policy(self):
        args=('--subject','Warlock','--level','7')
        self.assertEqual(cli(self.work,*args),cli(self.work,*args))
        subprocess.run(['node','--v8-pool-size=1',str(day.ROOT/'tests/adventure_spell_day.mjs')],check=True,timeout=10)
        with self.assertRaisesRegex(ValueError,'external'):
            day.execute(day.ROOT)
        with self.assertRaisesRegex(ValueError,'distinct reviewed'):
            day.execute(self.work, ['Bard'],[10])
