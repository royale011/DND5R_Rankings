"""New appointment arm only: cold Actor/IO, provenance, timing and custody."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from strength.adventure import field_edition, spell_day as day
from strength.adventure.module_loot_review import at


def cli(work, *args):
    return json.loads(subprocess.check_output([sys.executable, '-B', '-m', 'strength.adventure.spell_day',
                                               '--work', str(work), *args], cwd=day.ROOT, timeout=55))


def index(data, level=17):
    return {(r['condition'], r.get('arm')): r for r in data['rows'] if r['subject']=='Wizard' and r['level']==level}


def detections(row):
    return [e for e in row['events'] if e['kind']=='cast' and e['spell']=='Detect Magic']


class SpellDayRitualTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.work = Path(tmp.name)
        cls.flags = ('--subject', 'Wizard', '--level', '17', '--protect', 'Wish', '--protect', 'Healing Word')
        cls.data = cli(cls.work, *cls.flags, '--ritual-lead', '606')
        cls.rows = index(cls.data)

    def test_exact_window_native_book_and_separate_read(self):
        r = self.rows['early-long','book-ritual']
        base = self.rows['early-long',None]
        control = self.rows['early-long','slot-control']
        self.assertFalse(self.data['rankingEligible'])
        self.assertEqual(r['initial'], base['initial'])
        self.assertEqual(r['continuity'], base['continuity'])
        self.assertTrue(r['continuity']['sameActorAndIO'])
        self.assertEqual(r['parentEdition'], base['parentEdition'])
        for key in ('parentEdition', 'fieldEdition'):
            field_edition.verify(self.work/r[key])
        for key in ('start','end','event','history','before','after'):
            self.assertEqual(r['window'][key], base['window'][key])
        self.assertEqual(base['window']['dropped'], ['Wish'])
        self.assertEqual(control['window']['added'], ['Detect Magic'])
        self.assertNotIn('Wish',control['window']['dropped'])
        self.assertEqual(r['window']['protectedSpells'], ['Wish'])
        self.assertEqual(r['window']['added'], [])
        self.assertEqual(r['window']['dropped'], [])
        self.assertTrue(r['window']['ritualPlan'])
        self.assertIn('Wish', r['window']['prepared'])
        self.assertNotIn('Detect Magic', r['window']['prepared'])
        self.assertNotIn('Healing Word', r['window']['prepared'])
        self.assertIn('Detect Magic', r['initial']['access']['wizardBook'])
        receipt, = [e for e in r['events'] if e['kind']=='report']
        self.assertEqual(receipt['received'], 'received')
        self.assertLessEqual(receipt['at'], r['window']['start'])
        self.assertTrue(any(f['predicate']=='firstCargoLeadAfterReady' and f['value']==606 for f in receipt['learned']))
        ap = r['appointment']
        c = ap['casting']
        self.assertEqual(ap['status'], 'completed')
        self.assertEqual(c['start'], ap['ready'])
        self.assertEqual(c['end'], ap['arrival'])
        self.assertEqual(ap['arrival'], control['appointment']['arrival'])
        self.assertEqual(ap['arrival']-ap['ready'], 606)
        self.assertEqual(len({x['action'] for x in c['turns']}), 101)
        for i, step in enumerate(c['turns']):
            self.assertEqual((step['start'],step['end'],step['actionType'],step['channel']),
                             (c['start']+6*i,c['start']+6*(i+1),'Magic','main'))
        p = c['payment']
        self.assertEqual((p['action'],p['at'],p['phase'],p['route'],p['rank'],p['slotRank']),
                         (c['turns'][-1]['action'],c['end'],'success','ritual',1,None))
        self.assertEqual(p['components'], dict(verbal=True,somatic=True,materials=[]))
        for binding, name in ((p['rule'],'Ritual Adept'), (p['printing'],'Detect Magic')):
            rule = self.data['sources']['rules'][name]
            raw = (day.ROOT/rule['path']).read_bytes()
            self.assertEqual((binding['path'],binding['pointer'],binding['sha256']),
                             (rule['path'],rule['pointer'],hashlib.sha256(raw).hexdigest()))
            self.assertEqual(at(json.loads(raw),rule['pointer'])['source'], 'XPHB')
        self.assertEqual(c['slotsAfter'], c['slotsBefore'])
        self.assertEqual(c['slotsBefore'], base['window']['after']['operator']['slots'])
        self.assertEqual(r['final']['operator']['slots'], c['slotsBefore'])
        reads = [e for e in r['events'] if e['kind']=='read-aura']
        self.assertEqual(len(reads), 2)
        first = reads[0]
        self.assertEqual((first['start'],first['at'],first['expires']), (c['end'],c['end']+6,c['end']+600))
        self.assertNotIn(first['action'], {x['action'] for x in c['turns']})
        self.assertEqual(first['signalSchool'], 'abjuration')
        self.assertEqual(r['stations'][0]['choice'], 'sling')
        self.assertTrue(r['stations'][1]['reused'])
        self.assertFalse(r['stations'][2]['reused'])
        self.assertIsNone(r['stations'][2]['aura'])
        expired, = [e for e in r['events'] if e['kind']=='detect-magic-expiry']
        self.assertEqual(expired['at'], first['expires'])
        self.assertLess(expired['at'],r['stations'][2]['start'])
        self.assertEqual(detections(r), [])
        self.assertEqual(len(detections(control)), 2)

    def test_no_notice_no_wait_and_no_retroactive_rest(self):
        for condition in ('blind-long','missed-long','failed-study'):
            r = self.rows[condition,'book-ritual']
            base = self.rows[condition,None]
            self.assertEqual(r['appointment']['status'],'no-notice')
            self.assertIsNone(r['appointment']['lead'])
            self.assertIsNone(r['appointment']['casting'])
            self.assertEqual(r['stations'],base['stations'])
            self.assertFalse(r['window']['ritualPlan'])
        r = self.rows['interrupted','book-ritual']
        base = self.rows['interrupted',None]
        self.assertIsNone(r['window']['event'])
        self.assertEqual(r['window']['history'],base['window']['history'])
        self.assertEqual(r['window']['after'],base['window']['after'])
        self.assertEqual(r['appointment']['status'],'completed')  # appointment time is not rest time
        self.assertEqual(r['final']['operator']['slots'],base['window']['after']['operator']['slots'])
        short = self.rows['early-short','book-ritual']
        self.assertEqual(short['appointment']['status'],'completed')
        self.assertEqual(short['window']['end']-short['window']['start'],3600)
        self.assertEqual(short['window']['added'],[])

    def test_interrupted_last_action_and_real_book_handoff(self):
        failed = self.rows['early-long','ritual-interrupted']
        c = failed['appointment']['casting']
        end = failed['appointment']['arrival']
        self.assertEqual(failed['appointment']['status'],'casting-interrupted')
        self.assertEqual(len(c['turns']),100)
        self.assertEqual(c['end'],end-3)
        self.assertEqual(c['interruption']['at'],end-3)
        self.assertTrue(c['interruption']['cancelledAction'])
        self.assertIsNone(c['payment'])
        self.assertEqual(c['slotsBefore'],c['slotsAfter'])
        missing = self.rows['early-long','book-unavailable']
        ap = missing['appointment']
        self.assertEqual(ap['status'],'book-unavailable')
        self.assertIsNone(ap['casting'])
        tx, = [e for e in missing['inventoryHistory'] if e.get('itemId')=='own-book' and e['kind']=='give']
        self.assertEqual((tx['actionId'],tx['holder']), (ap['custodyAction'],'witness'))
        for r in (failed,missing):
            self.assertEqual(r['appointment']['arrival'],end)
            self.assertEqual(r['stations'][0]['start'],end)
            self.assertIsNone(r['stations'][0]['aura'])
            self.assertEqual(r['stations'][0]['from']['operator']['con'],'')
            self.assertEqual(r['window']['dropped'], [])
            self.assertEqual(detections(r),[])

    def test_zero_and_too_short_protected_fallback(self):
        for lead in (0,605):
            with self.subTest(lead=lead):
                rows = index(cli(self.work,*self.flags,'--ritual-lead',str(lead)))
                r = rows['early-long','book-ritual']
                ap = r['appointment']
                self.assertEqual(ap['status'],'insufficient-lead')
                self.assertIsNone(ap['casting'])
                self.assertEqual(r['stations'][0]['start'],ap['ready']+lead)
                self.assertEqual(r['window']['added'], ['Detect Magic'])
                self.assertNotIn('Wish',r['window']['dropped'])
                self.assertEqual(r['window']['protectedSpells'],['Wish'])
                casts = detections(r)
                self.assertEqual(len(casts),2)
                self.assertEqual(casts[0]['start'],r['stations'][0]['start'])
                self.assertEqual(casts[0]['slotsBefore'][0]-casts[0]['slotsAfter'][0],1)

    def test_cold_other_levels_and_unchanged_non_wizard_scope(self):
        data = cli(self.work,'--subject','Wizard','--subject','Warlock','--level','3','--level','7','--level','11',
                   '--ritual-lead','660')
        for level in (3,7,11):
            with self.subTest(level=level):
                r = index(data,level)['early-short','book-ritual']
                c = r['appointment']['casting']
                self.assertEqual(r['appointment']['status'],'completed')
                self.assertEqual(c['start']-r['appointment']['ready'],54)
                self.assertEqual(c['slotsBefore'],c['slotsAfter'])
                self.assertEqual(r['window']['added'],[])
                self.assertEqual(r['window']['budget'],int(level>=5))
        non_wizard = [r for r in data['rows'] if r['subject']=='Warlock']
        self.assertEqual(len(non_wizard),18)
        self.assertTrue(all('arm' not in r and 'appointment' not in r for r in non_wizard))

    def test_policy_helpers(self):
        subprocess.run(['node','--v8-pool-size=1',str(day.ROOT/'tests/adventure_spell_day_ritual.mjs')],
                       check=True,timeout=10)
