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

    def services(self, subject, case, goal):
        return [r for r in self.runs[subject][case]['services'] if r['goal']==goal]

    def test_report_scope_and_replay(self):
        self.assertEqual(set(self.subjects), set(study.SUBJECTS))
        self.assertEqual(self.report['edition'], 'preparation-study-v2')
        self.assertEqual(self.report['scope']['unboundEffects'], ['See Invisibility'])
        self.assertIsNone(self.report['formalScore'])
        self.assertIsNone(self.report['populationWeights'])
        self.assertFalse(self.report['rankingEligible'])
        for forbidden in ('/tmp/', str(ROOT)+'/', '5etools-src/', 'file://', 'familyWeight'):
            self.assertNotIn(forbidden, json.dumps(self.report))
        for k, s in self.subjects.items():
            self.assertEqual(len(s['parentInput']), 64)
            self.assertEqual(len(s['selectedInput']), 64)
            self.assertEqual(s['parentPointer'], '/profiles/2/alternatives/0' if k=='adept_at8_coverage' else '/profiles/0/alternatives/0')
            self.assertEqual(len(s['cases']), 34)
        repeat = cli('--subject', 'Artificer', '--case', 'relay-targeted')['subjects'][0]
        self.assertEqual(repeat['cases'], [self.runs['Artificer']['relay-targeted']])
        for name in ('preparation_study', 'preparation_services'):
            subprocess.run(['node','--v8-pool-size=1',f'tests/adventure_{name}.mjs'], cwd=ROOT, check=True)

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
        other, treatment=cli('--subject','Cleric','--reader',study.READERS[1],
                             '--case','relay-targeted','--case','respite-targeted')['subjects'][0]['cases']
        check=other['checks'][0];base=self.runs['Cleric']['relay-targeted']['checks'][0]
        self.assertEqual(check['rolls'],base['rolls']);self.assertNotEqual(check['modifier'],base['modifier'])
        self.assertEqual(check['pick'],study.READERS[1])
        # Two prior uses for this reader are separate from Prayer eligibility.
        first, retry = [s for s in treatment['services'] if s['goal']=='recovery']
        self.assertGreaterEqual(treatment['prayerInitial']['reader']['channelSpent'], 2)
        self.assertTrue(treatment['prayerInitial']['reader']['eligible'])
        self.assertEqual((first['before']['reader']['channel'],first['after']['reader']['channel']), (0,1))
        self.assertEqual(retry['before']['reader']['channel'], retry['after']['reader']['channel'])
        self.assertEqual(first['after']['reader']['slots'], first['before']['reader']['slots'])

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
        self.assertEqual(self.runs['control_shared_support']['respite-targeted']['services'][-1]['status'],'not-prepared')
        night=[x for x in self.runs['Artificer']['relay-targeted']['services'] if x['goal']=='night']
        self.assertEqual([(x['before'],x['after']) for x in night],[(0,150),(150,150)])
        self.assertEqual(night[-1]['status'],'still-active');self.assertIsNone(night[-1]['payment'])
        heals=[x for x in self.runs['Druid']['clinic-targeted']['services'] if x['goal']=='wound']
        self.assertTrue(all(x['after']-x['before']==x['payment']['hpRegained']>0 for x in heals))
        self.assertEqual(len({x['payment']['action'] for x in heals}),len(heals))

    def test_unbound_mechanic_has_a_real_quote_but_no_credit(self):
        subject='defence_and_utility'
        for row in self.services(subject,'spot-targeted','spot'):
            self.assertIn('See Invisibility',row['prepared'])
            self.assertEqual(row['missing'],['See Invisibility'])
            quote=row['unboundQuotes'][0]
            self.assertEqual((quote['spell'],quote['rank'],quote['seconds'],quote['printing']),('See Invisibility',2,6,'/spell/298'))
            self.assertGreater(row['slotsBefore'][1],0)
            self.assertEqual(row['status'],'missing-effect')
            for field in ('payment','met','before','after'):
                self.assertIsNone(row[field])
            self.assertEqual(row['slotsBefore'],row['slotsAfter'])
        self.assertEqual(self.runs[subject]['spot-targeted']['window']['added'],[])
        self.assertFalse(self.services('damage_with_other_control','spot-targeted','spot')[0]['met'])

    def test_greater_invisibility_attack_expiry_and_concentration(self):
        wizard='damage_with_other_control'
        greater=self.services(wizard,'active-conceal-targeted','activeConceal')[0]
        regular=self.services('low_coverage','active-conceal-targeted','activeConceal')[0]
        for row, spell, rank in [(regular,'Invisibility',2),(greater,'Greater Invisibility',4)]:
            self.assertEqual((row['payment']['spell'],row['payment']['rank']),(spell,rank))
            observation=row['observation']
            self.assertFalse(observation['afterCast'])
            atk=observation['attack']
            self.assertTrue(atk['wasInvisible'])
            self.assertEqual(atk['payer'],'reader')
            self.assertEqual(len(atk['rolls']),2)
            self.assertEqual(atk['natural'],max(atk['rolls']))
            self.assertNotEqual(atk['action'],row['payment']['action'])
        self.assertTrue(regular['after']);self.assertFalse(regular['met'])
        self.assertFalse(greater['after']);self.assertTrue(greater['met'])
        self.assertEqual(greater['payment']['until']-(greater['at']+6),60)
        self.assertFalse(greater['observation']['beforeExpiry'])
        self.assertTrue(greater['observation']['atExpiry'])
        hit=self.services(wizard,'active-conceal-disrupted','activeConceal')[0]
        self.assertEqual(hit['payment']['spell'],'Greater Invisibility')
        self.assertGreater(hit['observation']['damage']['amount'],0)
        self.assertEqual(hit['observation']['damage']['before'],'Greater Invisibility')
        self.assertEqual(hit['observation']['damage']['after'],'')
        self.assertTrue(hit['after']);self.assertFalse(hit['observation']['attack']['wasInvisible'])
        self.assertFalse(hit['met'])

    def test_book_content_custody_and_same_recovered_window(self):
        wizard='damage_with_other_control'; spell='Greater Invisibility'; other='control_for_martials'
        self.assertIn(spell,self.subjects[wizard]['initial']['book'])
        self.assertNotIn(spell,self.subjects[wizard]['initial']['ordinary'])
        self.assertNotIn(spell,self.subjects[other]['initial']['book'])
        short=self.runs[wizard]['active-conceal-short']['window']
        away=self.runs[wizard]['active-conceal-no-book']['window']
        absent=self.runs[other]['active-conceal-short']['window']
        self.assertEqual(short['known'],away['known']); self.assertEqual(short['known'],absent['known'])
        self.assertEqual([w['completed'] for w in (short,away,absent)],['short-rest']*3)
        self.assertEqual([w['bookAvailable'] for w in (short,away,absent)],[True,False,True])
        self.assertEqual([w['added'] for w in (short,away,absent)],[[spell],[],[]])
        self.assertEqual(away['slotsBefore'],away['slotsAfter'])
        self.assertIsNone(self.services(wizard,'active-conceal-baseline','activeConceal')[0]['payment'])
        self.assertIsNone(self.services(wizard,'active-conceal-no-book','activeConceal')[0]['payment'])
        self.assertEqual(self.services(wizard,'active-conceal-short','activeConceal')[0]['payment']['spell'],spell)

    def test_prayer_payment_real_time_healing_and_slot_rank(self):
        for subject,case,rank in [('low_coverage','respite-targeted',2),('Cleric','respite-upcast',3),('Paladin','respite-targeted',2)]:
            first,retry=self.services(subject,case,'recovery')
            pay=first['payment']; cast=first['casting']
            self.assertEqual((pay['spell'],pay['rank'],pay['channel']),('Prayer of Healing',rank,'main'))
            self.assertEqual((cast['requiredSeconds'],cast['finished']-cast['started']), (600,600))
            self.assertEqual([t['at'] for t in cast['turns']],list(range(first['at'],first['end'],6)))
            self.assertEqual(len(set(t['action'] for t in cast['turns'])),100)
            self.assertEqual(cast['turns'][-1]['action'],pay['action'])
            self.assertEqual(pay['paidAt'],first['end'])
            target,=pay['recipients']
            self.assertEqual(target['id'],'reader')
            hd=target['hitDie']; before=target['before']; after=target['after']
            self.assertEqual(len(target['rolls']),rank)
            self.assertEqual(target['hpRegained'],min(sum(target['rolls']),before['maxHp']-before['hp']))
            self.assertEqual(hd['faces'],8)
            self.assertEqual(hd['hpRegained'],max(1,hd['roll']+hd['modifier']))
            self.assertEqual(after['hitDice'],before['hitDice']-1)
            self.assertEqual(after['hp']-before['hp'],target['hpRegained']+hd['hpRegained'])
            self.assertEqual(first['after']['reader']['hp'],after['hp'])
            self.assertTrue(first['met']);self.assertFalse(retry['met'])
            self.assertEqual(retry['status'],'no-eligible-target')
            self.assertGreaterEqual(retry['at']-first['end'],3601)
            self.assertEqual(first['after']['reader']['lastAffectedAt'],first['end'])
            self.assertEqual(retry['before']['reader']['lastAffectedAt'],first['end'])
            self.assertEqual(retry['before'],retry['after'])
        self.assertEqual(self.runs['Cleric']['respite-targeted']['window']['added'],['Prayer of Healing'])
        self.assertEqual(self.services('Cleric','respite-baseline','recovery')[0]['status'],'not-prepared')
        self.assertEqual(self.services('low_coverage','respite-targeted','recovery')[0]['payment']['rule'],'Magical Secrets')

    def test_prayer_history_is_per_target_and_only_target_long_rest_reopens(self):
        subject='low_coverage'
        group=self.services(subject,'respite-group','recovery')[0]
        mixed,retry=self.services(subject,'respite-mixed','recovery')
        self.assertEqual([r['id'] for r in group['payment']['recipients']],['caster','reader'])
        self.assertEqual(sum(group['slotsBefore'])-sum(group['slotsAfter']),1)
        pre=self.runs[subject]['respite-mixed']['prayerInitial']
        self.assertEqual(pre['reader']['lastAffectedAt'],-3600)
        self.assertFalse(pre['reader']['eligible']);self.assertTrue(pre['caster']['eligible'])
        self.assertEqual([r['id'] for r in mixed['payment']['recipients']],['caster'])
        self.assertEqual(mixed['before']['reader'],mixed['after']['reader'])
        self.assertEqual(retry['status'],'no-eligible-target')
        for case,kind,seconds,allowed in [('respite-reset','long-rest',28800,True),('respite-short','short-rest',3600,False)]:
            first, blocked, third=self.services(subject,case,'recovery')
            receipt,=self.runs[subject][case]['recipientRests']
            self.assertTrue(receipt['receipt'])
            self.assertEqual((receipt['id'],receipt['kind'],receipt['at']-receipt['started']),('reader',kind,seconds))
            self.assertEqual(receipt['recovery'],'Actor.rest')
            self.assertEqual(receipt['after']['lastAffectedAt'],first['end'])
            self.assertEqual(receipt['after']['eligible'],allowed)
            self.assertEqual(third['before']['reader']['eligible'],allowed)
            self.assertEqual(blocked['status'],'no-eligible-target')
            self.assertEqual(third['met'],allowed)
            self.assertIsNone(blocked['payment'])

    def test_prayer_disruptions_do_not_create_recovery(self):
        subject='low_coverage'
        for case,reason in [('respite-disrupted','lost-concentration'),('respite-missed-action','missed-magic-action')]:
            row=self.services(subject,case,'recovery')[0]
            self.assertEqual(row['status'],'casting-interrupted')
            self.assertEqual(row['casting']['interruption']['reason'],reason)
            self.assertEqual(len(row['casting']['turns']),50)
            self.assertLess(row['end']-row['at'],600)
            self.assertEqual(row['before'],row['after'])
            self.assertIsNone(row['payment'])
        disrupted=self.services(subject,'respite-disrupted','recovery')[0]
        self.assertEqual(disrupted['casting']['previousConcentration'],'Invisibility')
        self.assertTrue(disrupted['casting']['readerVisibleAtStart'])
        self.assertEqual(disrupted['casting']['damage']['before'],'Prayer of Healing')
        self.assertEqual(disrupted['casting']['damage']['after'],'')
        far=self.services(subject,'respite-out-of-range','recovery')[0]
        self.assertEqual([e['distance'] for e in far['casting']['rangeEvents']],[35,5])
        self.assertEqual(far['casting']['excluded'],['reader'])
        self.assertEqual(far['end']-far['at'],600)
        self.assertEqual(far['payment']['recipients'],[])
        self.assertFalse(far['met']);self.assertEqual(far['before'],far['after'])
        late=self.services(subject,'respite-late','recovery')[0]
        self.assertEqual(late['status'],'too-late')
        self.assertEqual(late['casting']['turns'],[])
        self.assertEqual(late['before'],late['after']);self.assertIsNone(late['payment'])
