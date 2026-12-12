"""Cold CLI, real party selections; no generated fixture or runtime in the repo."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

from strength.adventure import preparation_study as study

ROOT = Path(__file__).resolve().parents[1]


def cli(*args):
    data = subprocess.check_output([sys.executable, '-B', '-m', 'strength.adventure.preparation_study', *args],
                                   cwd=ROOT, env={**os.environ, 'PYTHONHASHSEED': '0', 'PYTHONDONTWRITEBYTECODE': '1'})
    return json.loads(data)


class PreparationStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = cli()
        cls.subjects = {s['subject']: s for s in cls.report['subjects']}
        cls.runs = {k: {r['id']: r for r in s['cases']} for k, s in cls.subjects.items()}

    def test_report_scope_and_replay(self):
        self.assertEqual(set(self.subjects), set(study.SUBJECTS))
        self.assertIsNone(self.report['formalScore'])
        self.assertIsNone(self.report['populationWeights'])
        self.assertFalse(self.report['rankingEligible'])
        for forbidden in ('/tmp/', str(ROOT)+'/', '5etools-src/', 'file://', 'familyWeight'):
            self.assertNotIn(forbidden, json.dumps(self.report))
        for k, s in self.subjects.items():
            self.assertEqual(len(s['parentInput']), 64)
            self.assertEqual(len(s['selectedInput']), 64)
            self.assertEqual(s['parentPointer'], '/profiles/2/alternatives/0' if k=='adept_at8_coverage' else '/profiles/0/alternatives/0')
        repeat = cli('--subject', 'Artificer', '--case', 'relay-targeted')['subjects'][0]
        self.assertEqual(repeat['cases'], [self.runs['Artificer']['relay-targeted']])
        subprocess.run(['node','--v8-pool-size=1','tests/adventure_preparation_study.mjs'], cwd=ROOT, check=True)

    def test_candidate_histories_are_affordable_when_chosen(self):
        spells = json.loads((study.DATA/'spells/spells-xphb.json').read_bytes())['spell']
        rank = {r['name']: r['level'] for r in spells}
        for key, subject in self.subjects.items():
            cls = subject['pick'].split(':')[0]
            _, choices, caps, slots, _ = study.initial(key)
            current, book = set(), set()
            for row, cap, balance in zip(subject['initialHistory'], caps, slots, strict=True):
                def name(uid):
                    return uid.split('|')[0]
                if cls=='Wizard':
                    gained=row['bookAdd']
                    self.assertEqual(gained, choices[subject['pick']]['growth'][row['level']-1])
                    self.assertEqual(len(gained), 6 if not book else 2)
                    for uid in gained:
                        self.assertGreater(balance[rank[name(uid)]-1], 0)
                        self.assertNotIn(name(uid), book)
                        book.add(name(uid))
                if cls in ('Bard','Sorcerer','Ranger','Paladin'):
                    self.assertLessEqual(len(row['replace']),1)
                for change in row['replace']:
                    old,new=(change['remove'],change['add']) if cls=='Bard' else change
                    current.remove(name(old)); current.add(name(new))
                current.update(map(name,row['add']))
                self.assertEqual(len(current),cap)
                self.assertTrue(all(balance[rank[n]-1] for n in current))
                if cls=='Wizard': self.assertTrue(current<=book)
            self.assertEqual(current,set(subject['initial']['ordinary'] or subject['initial']['fixed']))
            if book: self.assertEqual(book,set(subject['initial']['book']))
        adept=self.subjects['adept_at8_coverage']
        self.assertEqual(adept['pick'], 'Bard:10:0:0:2:0')
        self.assertNotEqual(adept['initial']['ability'], self.subjects['low_coverage']['initial']['ability'])
        self.assertIn('Wall of Force',adept['initial']['always'])
        self.assertNotIn('Wall of Force',adept['initial']['fixed'])

    def test_actual_information_channel_failures_and_hidden_counterfactual(self):
        for runs in self.runs.values():
            high=runs['relay-targeted']; miss=runs['relay-missed']; low=runs['relay-vague']
            check=high['checks'][0]
            self.assertEqual(check['total'],max(check['floor'],*check['rolls'])+check['modifier'])
            self.assertGreaterEqual(check['total'],check['dc'])
            self.assertEqual(high['information'][1]['cost']['payer'],check['payer'])
            self.assertEqual(high['information'][1]['learned'],high['window']['known'])
            self.assertEqual(miss['information'][1]['learned'],high['window']['known'])
            self.assertEqual(miss['information'][-1]['status'],'failed')
            self.assertEqual(miss['information'][-1]['receive'],'rejected')
            self.assertEqual(low['window']['known'][0][0],'generalClaim')
            failed=runs['clinic-failed-check']; self.assertLess(failed['checks'][0]['total'],check['dc'])
            self.assertEqual(failed['information'][-1]['status'],'failed')
            for prefix in ('relay','clinic'):
                self.assertEqual(runs[prefix+'-blind']['checks'],[])
                for v in ('missed','failed-check','blind','vague'):
                    self.assertEqual(runs[prefix+'-'+v]['window']['added'],[])
            self.assertEqual(runs['relay-blind']['window'],runs['clinic-blind']['window'])
        other=cli('--subject','Cleric','--reader',study.READERS[1],'--case','relay-targeted')['subjects'][0]['cases'][0]
        check=other['checks'][0];base=self.runs['Cleric']['relay-targeted']['checks'][0]
        self.assertEqual(check['rolls'],base['rolls']);self.assertNotEqual(check['modifier'],base['modifier'])
        self.assertEqual(check['pick'],study.READERS[1])

    def test_receipts_own_cadence_and_paid_continuity(self):
        for name, runs in self.runs.items():
            cls=self.subjects[name]['pick'].split(':')[0]
            for case in runs.values():
                w=case['window']; rows=case['services']; balance=self.subjects[name]['initial']['slots']
                for index, entry in enumerate(rows):
                    if index==2:
                        self.assertEqual(w['slotsBefore'],balance)
                        balance=w['slotsAfter']
                    self.assertEqual(entry['slotsBefore'],balance)
                    pay=entry['payment']; expected=balance[:]
                    if pay:
                        expected[pay['rank']-1]-=1
                        self.assertGreaterEqual(expected[pay['rank']-1],0)
                        self.assertEqual(self.report['sources']['XPHB spells']['pointers'][pay['spell']],pay['printing'])
                        self.assertEqual(entry['status'],'executed')
                    self.assertEqual(entry['slotsAfter'],expected)
                    balance=expected
                if w['completed']:
                    self.assertEqual(w['at']-w['started'],3600 if w['kind']=='short' else 28800)
                    self.assertEqual(w['recovery'],'Actor.rest');self.assertTrue(w['receipt'])
                else:
                    self.assertEqual(w['kind'],'interrupted');self.assertLess(w['hp'][1],w['hp'][0])
                    self.assertEqual(w['slotsBefore'],w['slotsAfter']);self.assertIsNone(w['receipt'])
                self.assertLessEqual(len(w['added']),w['budget']);self.assertEqual(len(w['dropped']),len(w['added']))
                if cls in ('Bard','Sorcerer') or w['kind']=='interrupted' or (w['kind']=='short' and cls!='Wizard'):
                    self.assertEqual(w['budget'],0)
                if cls in ('Paladin','Ranger') or w['kind']=='short': self.assertLessEqual(w['budget'],1)
        self.assertEqual(self.runs['control_for_martials']['relay-short']['window']['added'],['Invisibility'])
        self.assertEqual(set(self.runs['Artificer']['relay-targeted']['window']['added']),{'Darkvision','Invisibility'})
        self.assertEqual(set(self.runs['Druid']['clinic-targeted']['window']['added']),{'Daylight','Darkvision'})
        self.assertEqual(self.runs['Ranger']['clinic-targeted']['window']['added'],['Daylight'])

    def test_conditional_order_and_independently_observed_effects(self):
        cmp=self.report['firstShiftRequestsMet']['relay']
        # A local reversal, not a condition imposed on the producer.
        self.assertLess(cmp['Artificer']['baseline'],cmp['low_coverage']['baseline'])
        self.assertGreater(cmp['Artificer']['targeted'],cmp['low_coverage']['targeted'])
        for cls,rule in [('control_shared_support','Magical Secrets'),('adept_at8_coverage','Evocation Adept')]:
            block=[x for x in self.runs[cls]['containment-targeted']['services'] if x['goal']=='barrier']
            self.assertEqual([x['met'] for x in block],[True,True,False]);self.assertEqual(block[-1]['status'],'out-of-slots')
            self.assertEqual([x['after'] for x in block],[10,10,20]); self.assertEqual(block[0]['payment']['rule'],rule)
        self.assertEqual(self.runs['low_coverage']['respite-targeted']['services'][-1]['status'],'missing-effect')
        self.assertIsNone(self.runs['low_coverage']['respite-targeted']['services'][-1]['met'])
        self.assertEqual(self.runs['control_shared_support']['respite-targeted']['services'][-1]['status'],'not-prepared')
        night=[x for x in self.runs['Artificer']['relay-targeted']['services'] if x['goal']=='night']
        self.assertEqual([(x['before'],x['after']) for x in night],[(0,150),(150,150)])
        self.assertEqual(night[-1]['status'],'still-active');self.assertIsNone(night[-1]['payment'])
        heals=[x for x in self.runs['Druid']['clinic-targeted']['services'] if x['goal']=='wound']
        self.assertTrue(all(x['after']-x['before']==x['payment']['hpRegained']>0 for x in heals))
        self.assertEqual(len({x['payment']['action'] for x in heals}),len(heals))
