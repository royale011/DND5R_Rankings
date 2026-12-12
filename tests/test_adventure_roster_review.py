"""Exact public joins, source receipt checks and the real opt-in joint route."""
import copy
from collections import Counter
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from strength.adventure import roster_review as review, source_census as census
from strength.resources import public_scope


class RosterReview(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.work = Path(self.scratch.name)
        self.run_dir = self.work / 'census'
        self.plan_path = self.run_dir / 'plan.json'
        self.plan = dict(schema=1, scope='source-projection-only', ranking_eligible=False,
                         variant='same', window=0, stock=0, paid=False, population='cold-input-registry',
                         resource_index=None, source_census_sha256=hashlib.sha256(Path(census.__file__).read_bytes()).hexdigest(),
                         subjects={'Wizard': dict(group='官方', cls='Wizard', base=True, limit_level=20),
                                   'base:Captain/TLotRR': dict(group='合作方／出版第三方', cls='Captain', base=True, limit_level=10)},
                         cases=[dict(identity='Wizard', level=16)],
                         excluded=[dict(identity='base:Captain/TLotRR', level=16, status='outside-published-career', limit_level=10)])
        census.write(self.plan_path, self.plan)

    def test_current_exact_population_and_independent_scope_regeneration(self):
        audited = review.reconcile(self.run_dir)
        rows = audited['identities']
        regenerated = public_scope.main(self.work / 'independent')
        independently_admitted = {row['identity'] for row in regenerated if row['status'] == 'included'}
        self.assertEqual(len(independently_admitted), 559)
        self.assertEqual(audited['formal_count'], 574)
        split = audited['formal_vs_cold']
        self.assertEqual(set(split['overlap']), independently_admitted)
        self.assertEqual(split['right_only'], [])
        self.assertEqual(len(split['left_only']), 15)
        self.assertEqual({k for k,v in rows.items() if v['role'] == 'build'}, set(split['left_only']))
        self.assertEqual(Counter(r['status'] for r in regenerated), {'included': 559, 'historical': 33, 'unverified': 3})
        self.assertEqual(audited['native_admission_counts'], {'default-base':13, 'default-subclass':4, 'opt-in-subclass-registry':12})
        self.assertEqual(rows['Cleric/Light Domain/XPHB']['native_admission']['subclass_acquired_at'], 3)
        self.assertEqual(rows['Artificer']['publication']['source'], 'EFA')
        self.assertEqual(rows['Wizard/Theurgy/Life Domain/XPHB']['print_registry']['领域来源'], 'Cleric/Life Domain/XPHB')
        for key in ('Artificer/Maverick/ExploringEberron24', 'Cleric/Nature Domain/PHB', 'Wizard/Theurgy/Life Domain/XPHB'):
            self.assertTrue(rows[key]['cold_admitted'])
            self.assertEqual(rows[key]['native_admission']['status'], 'not-registered')
        self.assertEqual(rows['base:Captain/TLotRR']['census_levels'], [{'status':'outside-published-career', 'level':16}])
        self.assertEqual(rows['Wizard']['census_levels'], [{'status':'not-observed', 'level':16}])
        self.assertTrue(all(r['observed_full_run'] == 'not-assessed' for r in rows.values()))

    def test_duplicates_missing_wrong_scope_and_invented_identity_fail(self):
        with self.assertRaisesRegex(ValueError, 'duplicate JSON key'):
            review.decode(b'{"subjects":{"Wizard":{},"Wizard":{}}}')
        with self.assertRaisesRegex(ValueError, 'duplicate or empty CSV'):
            review.csv_rows(b'identity,status\nWizard,included\nWizard,historical\n', 'identity')
        bad = copy.deepcopy(self.plan)
        bad['cases'] *= 2
        with self.assertRaisesRegex(ValueError, 'duplicate census'):
            review.plan_cases(bad)
        bad = copy.deepcopy(self.plan)
        bad['excluded'] = []
        with self.assertRaisesRegex(ValueError, 'missing subject/level'):
            review.plan_cases(bad)
        bad = copy.deepcopy(self.plan)
        bad['subjects']['wizard'] = bad['subjects'].pop('Wizard')
        bad['cases'][0]['identity'] = 'wizard'
        census.write(self.plan_path, bad)
        with self.assertRaisesRegex(ValueError, 'unknown exact cold identity'):
            review.reconcile(self.plan_path)
        bad = copy.deepcopy(self.plan)
        bad['subjects']['Wizard']['base'] = False
        census.write(self.plan_path, bad)
        with self.assertRaisesRegex(ValueError, 'changes scope, role or limit'):
            review.reconcile(self.plan_path)

    def test_actual_no_index_source_receipt_and_tampered_print(self):
        key = 'Cleric/Light Domain/XPHB'
        case = dict(identity=key, level=4)
        self.plan['subjects'] = {key:dict(group='官方', cls='Cleric', base=False, limit_level=20)}
        self.plan['cases'], self.plan['excluded'] = [case], []
        census.write(self.plan_path, self.plan)
        receipt = self.run_dir / 'cases' / (census.stamp(case) + '.json')
        subprocess.run([sys.executable, '-B', '-m', 'strength.adventure.source_census', '--case', key, '4',
                        '--out', str(receipt)], cwd=review.ROOT, timeout=60, check=True)
        report = review.reconcile(self.run_dir)
        self.assertEqual(report['source_census']['state'], 'receipts-without-report')
        self.assertEqual(report['source_census']['status_counts']['projected'], 1)
        self.assertFalse(report['source_census']['missing'])
        row = report['identities'][key]
        self.assertEqual(row['census_levels'][0]['alternatives'][0]['subjectRef']['pointer'], row['native_admission']['source_ref']['pointer'])
        self.assertEqual(row['observed_execution'], 'not-observed')
        raw = review.decode(receipt.read_bytes())
        raw['sources'][0]['sha256'] = '0' * 64
        census.write(receipt, raw)
        with self.assertRaisesRegex(ValueError, 'raw source hash mismatch'):
            review.reconcile(self.run_dir)

    def test_real_native_route_and_non_cosmetic_variation(self):
        report = review.reconcile(self.plan_path, run_native=True)
        x = report['native_probe']
        self.assertEqual(x['subjects'], ['Wizard','Cleric','Warlock','Rogue'])
        self.assertEqual([r['received'] for r in x['contrasts']], [True, False, False])
        self.assertEqual([r['teleport'] for r in x['contrasts']], [True, True, False])
        self.assertEqual([r['materialFailure'] for r in x['contrasts']], [False, False, True])
        self.assertEqual(report['identities']['Wizard']['observed_execution'], 'authored-joint-route-only')
        self.assertEqual(report['identities']['Wizard']['observed_full_run'], 'not-assessed')
        self.assertEqual(report['identities']['Wizard/Abjurer/XPHB']['observed_execution'], 'not-observed')
        renamed = [dict(x['contrasts'][0], variant=v) for v in ('ordinary','absent','iron')]
        with self.assertRaisesRegex(ValueError, 'no independently interpretable'):
            review.probe_variation(renamed, x['subjects'])


if __name__ == '__main__':
    unittest.main()
