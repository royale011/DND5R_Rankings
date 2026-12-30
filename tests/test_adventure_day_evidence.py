"""Cold CLI runs and checks against the committed native receipts, not mock play."""
import copy
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from strength.adventure.day_evidence import adjudicate
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import verify_bundle


def fraction(x):
    return Fraction(x['numerator'], x['denominator']) if x is not None else None


def score(case):
    return fraction(case['taskResult']['exactValue'])


class NativeDayEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.work = Path(tmp.name) / 'evidence'
        cls.command = [sys.executable, '-B', '-m', 'strength.adventure.day_evidence', '--work', str(cls.work)]
        proc = subprocess.run(cls.command, cwd=ROOT, capture_output=True, text=True, timeout=90)
        if proc.returncode:
            raise RuntimeError(proc.stderr)
        cls.console = json.loads(proc.stdout)
        cls.report = json.loads((cls.work / 'report.json').read_bytes())
        cls.days = cls.report['days']
        cls.plans = {}
        cls.records = {}
        cls.trace = {}
        for id in cls.days:
            cls.plans[id] = json.loads((cls.work / id / 'plan.json').read_bytes())
            cls.records[id] = [json.loads(line) for line in (cls.work / id / 'observations.jsonl').read_bytes().splitlines()]
            cls.trace[id] = {r['case']['id']:r for r in cls.records[id][:-1]}

    def test_scope_inputs_and_no_parent_mutation(self):
        self.assertFalse(self.console['rankEligible'])
        self.assertEqual(self.console['cases'], {'3D':4, '4B':14})
        self.assertFalse(self.report['rankEligible'])
        for id, row in self.days.items():
            self.assertFalse(row['rankEligible'])
            self.assertFalse(row['contract']['criteriaRevision']['executionBound'])
            self.assertTrue(row['parentsUnchanged'])
            self.assertEqual(sha((self.work / id / 'observations.jsonl').read_bytes()), row['observationsSha256'])
            parent = verify_bundle(self.work / id / row['parent'], row['parent'])
            edition = verify_bundle(self.work / id / row['edition'], row['edition'])
            entry = 'adventure/breach.mjs' if id == '3D' else 'adventure/parley.mjs'
            self.assertNotIn(entry, parent)
            self.assertIn(entry, edition)
            self.assertEqual(row['card']['pointer'], '/cards/13' if id == '3D' else '/cards/16')

    def test_breach_survival_extraction_closure_and_regional_alternate(self):
        rows = self.days['3D']['cases']
        for key, expect in [('protected-trip', 1), ('without-screen', Fraction(9,40)), ('without-fold', Fraction(31,40))]:
            self.assertEqual(score(rows[key]), expect)
            parts = rows[key]['taskResult']['parts']
            self.assertEqual({k:fraction(p['weightPercent']) for k,p in parts.items()},
                             dict(opener=Fraction(55,2), extraction=Fraction(55,2),
                                  origin=Fraction(45,2), seal=Fraction(45,2)))
            self.assertEqual(rows[key]['measures']['survived'], 4)
            self.assertEqual(rows[key]['measures']['survivalDenominator'], 4)
            self.assertFalse(rows[key]['measures']['regionalCure'])
        protected = rows['protected-trip']['measures']
        self.assertEqual(sorted(protected['returnedD1']), ['Bard','Fighter','Rogue','Wizard'])
        self.assertTrue(protected['truePhysicalClosure'])
        self.assertFalse(rows['without-screen']['measures']['enteredD1'])
        self.assertTrue(rows['without-fold']['measures']['portalOpenAtHorizon'])
        self.assertFalse(rows['without-fold']['measures']['truePhysicalClosure'])
        self.assertIsNone(rows['conditional-C6']['taskResult'])
        self.assertTrue(rows['conditional-C6']['measures']['regionalCure'])
        self.assertTrue(rows['conditional-C6']['measures']['restorationWitnesses'])

    def test_before_inspection_can_prove_a_missed_earlier_deadline(self):
        from strength.adventure import decision_days as days, day_evidence as de
        bundle=self.work/'4B'/de.DAYS['4B'][1]
        for office,low in [('delegate',Fraction(1,4)), ('revoked',Fraction(0))]:
            with self.subTest(office=office):
                case={**days.plan.request('4B','reneged',622392),'horizon':'before-inspection'}
                case['world']['office']=office
                row,_=days.execute([de.WORKER,'4B',bundle],dict(day='4B',cases=[case]))
                events,deadline=de.check_trace('4B',row)
                self.assertIsNone(deadline)
                result,_=de.verify_parley(row,events,deadline)
                weights={k:Fraction(v) for k,v in days.plan.WEIGHTS['4B'].items()}
                scored=de.task_result('4B',weights,row,result,deadline)
                self.assertIs(result['hostage'][0],False)
                self.assertEqual(scored['parts']['hostage']['status'],'verified-closed-component')
                self.assertIsNone(result['truce'][0])
                self.assertEqual(list(map(fraction,scored['conservativeInterval'])),[low,low+Fraction(1,2)])
                row['observedThrough']=row['times']['hostage-window']-1
                with self.assertRaises(ValueError):de.verify_parley(row,events,deadline)

    def test_parley_same_roster_lawful_routes_and_no_unpaid_wizard(self):
        rows = self.days['4B']['cases']
        trace = self.trace['4B']
        self.assertTrue(all(r['roster'] == trace['lock-none']['roster'] for r in trace.values()))
        for key, actor in {'lock-Wizard':'Wizard', 'lock-Rogue':'Rogue', 'exchange-Rogue':'Rogue',
                           'warden-release':'warden'}.items():
            m = rows[key]['measures']
            self.assertEqual(score(rows[key]), 1)
            self.assertEqual(m['releaseBy'], actor)
            self.assertEqual(set(m['actualExits']), {'Iri','Fen'})
            self.assertEqual(set(m['arrivals']), {'Iri','Fen'})
            self.assertEqual(m['finalCaptivePositions'], {'Iri':'refuge','Fen':'refuge'})
            self.assertLess(m['releaseAt'], m['hostageDeadline'])
        for key in ('lock-none','exchange-none','exchange-Wizard'):
            m = rows[key]['measures']
            self.assertEqual(score(rows[key]), Fraction(3,4))
            self.assertTrue(any(n['request'] == 'release' and n['accepted'] for n in m['willingness']))
            self.assertTrue(m['countermand'])
            self.assertFalse(m['arrivals'])
            self.assertIsNone(m['releaseBy'])
        self.assertTrue(rows['lock-Wizard']['measures']['paidKnock'])
        self.assertFalse(rows['exchange-Wizard']['measures']['paidKnock'])
        self.assertFalse(rows['exchange-Wizard']['measures']['wizardActuallyPreparedKnock'])
        wizard = trace['exchange-Wizard']['observations']['Wizard']
        self.assertTrue(wizard['visible']['locked'])
        self.assertEqual(wizard['visible']['zone'], 'yard')
        self.assertNotIn('Knock', wizard['state']['prepared'])
        self.assertTrue(rows['lock-Wizard']['measures']['alarmWitnesses'])
        self.assertFalse(rows['quiet-night']['measures']['alarmWitnesses'])
        warden = trace['warden-release']['audit']
        self.assertTrue(any(e['type'] == 'completion' and e['actorId'] == 'warden' and
                            e['declaration'] == {'adapterId':'unlock','method':'key'} for e in warden))

    def test_authority_next_day_and_incomplete_are_not_substitutes(self):
        day = self.days['4B']
        rows = day['cases']
        self.assertEqual(rows['lock-none']['measures']['tradeBy'], 'marshal')
        self.assertEqual(rows['office-principal']['measures']['tradeBy'], 'trade-authority')
        self.assertTrue(rows['office-claimant']['measures']['unauthorizedPhysicalOpening'])
        for key in ('office-claimant','office-revoked'):
            self.assertEqual(score(rows[key]), Fraction(1,2))
            self.assertIsNone(rows[key]['measures']['tradeBy'])
        for key in ('yard-hazard','withdrawal'):
            self.assertEqual(score(rows[key]), Fraction(1,4))
            self.assertFalse(rows[key]['taskResult']['parts']['truce']['value'])
        self.assertTrue(rows['yard-hazard']['measures']['bilateralOrdersInForce'])
        self.assertFalse(rows['withdrawal']['measures']['bilateralOrdersInForce'])
        task = rows['before-inspection']['taskResult']
        self.assertFalse(rows['before-inspection']['horizonClosed'])
        self.assertEqual(task['status'], 'incomplete')
        for key in ('trade','hostage'):
            self.assertIs(task['parts'][key]['value'], True)
            self.assertTrue(task['parts'][key]['eventWitnesses'])
        self.assertIsNone(task['parts']['truce']['value'])
        self.assertIsNone(task['nativeValue'])
        self.assertIsNone(task['exactValue'])
        self.assertEqual([fraction(x) for x in task['conservativeInterval']], [Fraction(1,2), 1])
        self.assertEqual((task['verifiedPartCount'],task['partDenominator']), (2,3))
        match = next(c for c in day['contrasts'] if c['axis'] == 'observation horizon')
        self.assertIsNone(match['exactDeltaRightMinusLeft'])
        for key in ('trade','hostage'):
            a,b = match['receipts'][key]
            self.assertEqual(a['eventWitnesses'], b['eventWitnesses'])
        self.assertIsNone(match['receipts']['truce'][0]['value'])

    def test_checker_refuses_forged_weights_awards_or_shortcut(self):
        for flaw in ('weight','award','call'):
            with self.subTest(flaw=flaw):
                plan = self.plans['3D']
                records = copy.deepcopy(self.records['3D'])
                if flaw == 'weight':
                    records[-1]['contract']['parts'][0]['weight'] = [28,1]
                elif flaw == 'award':
                    records[1]['report']['objectives']['parts'][0]['value'] = True
                else:
                    records[0]['calls'].pop(0)
                with self.assertRaisesRegex(ValueError, {'weight':'printed weights', 'award':'disagrees',
                                                         'call':'not exhaustive'}[flaw]):
                    adjudicate(plan, records)

    def test_cli_rejects_existing_or_in_tree_work(self):
        for target in (self.work, ROOT / 'not-an-external-directory'):
            proc = subprocess.run([*self.command[:-1],str(target),'--day','4B'], cwd=ROOT,
                                  capture_output=True,text=True,timeout=10)
            self.assertEqual(proc.returncode,2)
            self.assertIn('error:',proc.stderr)


if __name__ == '__main__':
    unittest.main()
