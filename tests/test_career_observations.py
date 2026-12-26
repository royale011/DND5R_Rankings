"""Validate the unscored portfolio independent of the printed rankings."""
import csv
import gzip
import json
import unittest

from strength import career_view
from strength.adventure import career_fighter as martial,career_report, wizard_portfolio_report as wizard
from strength.adventure.knock_roles import CONFIRM,FINAL
from strength.adventure.career_replay import SEEDS
from strength.storage import ROOT,checksum

CASES=career_view.PATH
BOOKS=CASES.with_name('wizard-options-20261218')


def table(file):
    opener=gzip.open if file.suffix=='.gz'else open
    with opener(file,'rt',encoding='utf-8-sig',newline='')as stream:return list(csv.DictReader(stream))


class Observations(unittest.TestCase):
    def test_exclusive_guide_packages_and_paid_alternatives(self):
        a=martial.supplies('archer','A',40)
        b=martial.supplies('archer','B',40)
        self.assertEqual((a['arrowsAtStart'],a['guideGP'],a['remainingGP']),(40,3,14))
        self.assertEqual((b['arrowsAtStart'],b['guideGP'],b['remainingGP']),(20,50,13))
        self.assertNotIn('component pouch',a['gear'])
        self.assertIn('component pouch',b['gear'])
        with self.assertRaises(ValueError):martial.supplies('archer','A',20)
        self.assertEqual((martial.switch_level('archer',3),martial.switch_level('hybrid',3)),(11,14))

    def test_complete_stage_table_and_independent_data(self):
        # Full source verification runs in a checkout with initialized rule
        # submodules. Offline readers can verify all stored result files.
        if (ROOT/'5etools-src/data/backgrounds.json').is_file():
            career_report.verify(CASES)
        meta=json.loads((CASES/'report.json').read_bytes())
        for f,h in meta['files'].items():self.assertEqual(checksum(CASES/f),h)
        self.assertFalse(meta['rankingEligible'])
        self.assertEqual(meta['inputs'],1100)
        self.assertEqual(meta['exposure']['total'],10940)
        observations=career_view.dataset()
        self.assertEqual(len(observations),20)
        for row in observations.values():
            self.assertEqual(len(row['books']),9)
            for mixed,scout,current,_ in row['books'].values():
                self.assertAlmostEqual(.75*mixed+.25*scout,current,places=7)
        for n in ('20','40'):
            self.assertEqual(observations['1/both/0'][n]['support'][0],observations['1/both/0'][n]['support'][1])
            t=observations['3/both/0'][n]
            self.assertEqual(t['change2'],t['support'][:4])
            self.assertLess(t['change3'][0],t['change3'][1])
        self.assertEqual(len(table(CASES/'all.csv')),200)
        self.assertEqual(len(table(CASES/'paired.csv.gz')),4400)

    def test_recovery_budget_and_actual_turn_boundaries(self):
        x=table(CASES/'respite.csv')
        self.assertEqual(sum(int(r['samples'])for r in x),56320)
        self.assertEqual(sum(int(r['casts'])for r in x),19256)
        self.assertEqual(sum(int(r['hurtCasts'])for r in x),526)
        self.assertTrue(all(int(r['liberal'+field+s])==0 for r in x
                            for field in ('alive','delivery')for s in ('Up','Down')))
        phases=table(CASES/'split.csv')
        self.assertTrue(all(int(r['wait-onlyTurn/deliveryChanged'])==0 for r in phases))
        self.assertEqual(sum(int(r['wait-costlyWait/deliveryChanged'])for r in phases if r['day']=='9'),10)
        self.assertEqual(sum(int(r['cost-ten/deliveryChanged'])for r in phases if r['day']=='19'),10)

    def test_school_paths_and_assignment_confirmation(self):
        meta=wizard.verify(BOOKS)
        self.assertFalse(meta['rankEligible'])
        self.assertTrue(set(SEEDS).isdisjoint(CONFIRM))
        history=table(BOOKS/'paths.csv.gz')
        self.assertEqual(len(history),2000)
        self.assertEqual(len({r['identity']for r in history}),9)
        learning,heldout=[table(BOOKS/k)for k in ('locks.csv.gz','confirmation.csv.gz')]
        final=table(BOOKS/'final.csv.gz')
        self.assertTrue(set(FINAL).isdisjoint((*SEEDS,*CONFIRM)))
        self.assertEqual(wizard.lock_checks(learning,heldout)+
                         [dict(v,panel='final')for v in wizard.lock_checks(learning,final)
                          if v['panel']=='confirmation'],
                         [{k:(float(v) if k in ('eligiblePP','fullPP','conditionMass')else
                              int(v) if k in ('casts','n')else v)for k,v in r.items()}
                          for r in table(BOOKS/'conditional.csv')])
        result=wizard.confirm(learning,heldout)
        self.assertEqual(result,json.loads(gzip.decompress((BOOKS/'movement.json.gz').read_bytes())))
        last=wizard.confirm(learning,final,new_panel=True)
        self.assertEqual(last,json.loads(gzip.decompress((BOOKS/'last-movement.json.gz').read_bytes())))
        self.assertEqual(len(result),6384)
        for x in result+last:
            if x['team']=='mixed':
                self.assertEqual(x['ref'],0)
        heldout[0]['seed']=SEEDS[0]
        with self.assertRaises(ValueError):wizard.confirm(learning,heldout)
