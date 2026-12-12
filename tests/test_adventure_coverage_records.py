"""Cross-check the public case receipts, never attach them to a score."""
from collections import Counter, defaultdict
import csv
from fractions import Fraction
import json
import unittest

from strength.adventure import origin_rollup, study_sensitivity
from strength.adventure.live_pilot import ROOT, sha

BASE=ROOT/'docs/work-notes/adventure-policy-evidence/coverage-20261212'


def read(name):
    return json.loads((BASE/(name+'.json')).read_bytes())


class CoverageRecords(unittest.TestCase):
    def sheet(self,name,expected=None):
        path=BASE/(name+'.csv')
        if not expected:
            expected=read('missions')['tables'][name]
        self.assertEqual(sha(path.read_bytes()),expected)
        with path.open(encoding='utf-8',newline='') as stream:
            return list(csv.DictReader(stream))

    def test_histories_do_not_reweight_the_parent(self):
        report=read('wizard-books')
        self.assertFalse(report['rankingEligible'])
        rows=self.sheet('decisions',report['tables']['decisions.csv'])
        self.assertEqual(len(rows),992)
        by_level=defaultdict(float)
        conflicts=set()
        for r in rows:
            lv=int(r['level'])
            key=(r['identity'],r['shelf'],lv)
            by_level[key]+=float(r['weight'])
            self.assertEqual(int(r['bookCount']),6+2*(lv-1))
            if r['shelf']=='same' and r['missingBefore']:
                conflicts.add((*key,r['family'],r['alternative']))
        self.assertEqual(len(conflicts),report['oldConflictsReplayed'])
        self.assertEqual(len(by_level),72)
        self.assertTrue(all(abs(v-1)<1e-8 for v in by_level.values()))

    def test_all_study_seats_and_total_dice_distributions(self):
        report=read('missions')
        self.assertIs(report['rankingEligible'],False)
        rows=self.sheet('study')
        clocks=Counter()
        identities=defaultdict(set)
        sure=Counter()
        for r in rows:
            lv=r['level']
            identities[lv].add(r['identity'])
            p=study_sensitivity.chance(int(r['modifier']),int(r['floor']),int(r['dice']),14)
            self.assertEqual(p,Fraction(r['checkChance']))
            self.assertEqual(int(r['seeds']),12)
            self.assertEqual(r['checks'],r['walk180'])
            self.assertEqual(r['checks'],r['dash84'])
            self.assertEqual(int(r['walk84']),0 if int(r['walkSeconds'])>=84 else int(r['checks']))
            clocks.update({key:int(r[key]) for key in ('walk180','walk84','dash84')})
            sure[lv]+=int(p==1)
        self.assertEqual(dict(clocks),dict(walk180=17871,walk84=2420,dash84=17871))
        self.assertEqual(len(rows),2252)
        self.assertEqual(len(identities['3']),574)
        for lv,group in report['sources'].items():
            if lv=='oaths':
                continue
            self.assertEqual(group['control']['identities'],len(identities[lv]))
            self.assertEqual(set(group['control']['excluded']),identities['3']-identities[lv])
            self.assertFalse(group['control']['rankingEligible'])
        for group in read('sensitivity')['levels']:
            self.assertEqual(sure[str(group['level'])],group['counts']['certainAt14'])
        self.assertEqual(sum(sure.values()),252)

    def test_common_controls_match_actual_party_without_casting(self):
        rows=self.sheet('party')
        self.assertEqual(len(rows),39*4)
        self.assertEqual(sum(int(r['slots']) for r in rows),264)
        self.assertEqual(sum(int(r['delivered']) for r in rows),1340)
        self.assertEqual(sum(int(r['studyOnly']) for r in rows),1260)
        self.assertEqual(sum(r['newSeat']=='True' for r in rows),40)
        for r in rows:
            self.assertEqual(int(r['paper'])+int(r['slots']),12)
            if r['newSeat']=='True' or r['slots']=='0':
                self.assertEqual(r['studyOnly'],r['delivered'])

    def test_early_long_rest_and_short_rest_are_different(self):
        data=self.sheet('wizard')
        self.assertEqual(len(data),312)
        for row in data:
            if row['subject']=='Wizard':
                continue
            expected=row['condition']=='early-long' or (row['condition']=='early-short' and int(row['level'])>=5)
            self.assertEqual(int(row['changes']),int(expected))
            if int(row['tripSlots']):
                self.assertEqual(row['mistyStepInBook'],'True')
        rows=self.sheet('oaths')
        self.assertEqual(len(rows),16)
        for row in rows:
            self.assertEqual(int(row['changes']),int(row['received']=='True' and row['rest']=='long-rest'))
            self.assertEqual(int(row['rankPaid']),0 if row['arm']=='reserve-slot' else 2)

    def test_same_name_has_only_one_provenance_credit(self):
        detail=dict(original=['A','B'],located={'A':['prepared']},otherRoutes=['A'])
        amounts=origin_rollup.tally(detail,[{'A','B'},set()])
        self.assertEqual((amounts['found'],amounts['overlaps'],amounts['unresolvedNames']),(2,1,0))
        self.assertEqual(amounts['otherUsesUnproved'],1)
        with self.assertRaises(ValueError):
            origin_rollup.tally(detail,[{'C'}])

    def test_registered_grant_corrections(self):
        a=read('grant-audit')
        g=read('grant-terms')
        self.assertEqual(a['receipts'],g['originalAudit'])
        self.assertEqual(len(a['revisions']),18)
        self.assertEqual(sum(a['counts'].values()),3000)
        self.assertEqual(len(g['changes']),a['counts']['mismatch']+a['counts']['omitted'])
        self.assertFalse(g['paymentAuthority'] or g['rankingEligible'])
