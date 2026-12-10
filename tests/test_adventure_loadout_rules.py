"""Source-backed declaration checks; this package never grants live resources."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / 'strength/adventure/loadout_rules'


class LoadoutRules(unittest.TestCase):
    def run_script(self, path):
        env = {**os.environ, 'DND_RULE_SOURCE_ROOT': str(ROOT), 'PYTHONDONTWRITEBYTECODE': '1',
               'PYTHONUTF8': '1', 'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1',
               'MKL_NUM_THREADS': '1', 'NUMEXPR_NUM_THREADS': '1', 'UV_THREADPOOL_SIZE': '1'}
        result = subprocess.run([sys.executable, '-B', str(PACKAGE / path)], cwd=ROOT,
                                env=env, text=True, encoding='utf-8', capture_output=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def test_source_package_and_declared_regressions(self):
        manifest = json.loads((PACKAGE / 'manifest.json').read_bytes())
        self.assertFalse(manifest['runtime_authority'])
        for name, expected in manifest['files'].items():
            self.assertEqual(hashlib.sha256((PACKAGE / name).read_bytes()).hexdigest(), expected, name)
        self.run_script('test_validate.py')

    def test_independent_declared_history_boundaries(self):
        rows = json.loads(self.run_script('evidence/independent-boundaries.py'))['checks']
        self.assertEqual(len(rows), 17)
        self.assertTrue(all(row['status'] in ('accepted-within-declared-scope', 'Invalid', 'Unknown') for row in rows))

    def test_original_counterexamples_remain_rejected(self):
        rows = json.loads(self.run_script('evidence/independent-probes.py'))
        self.assertEqual(len(rows), 8)
        for row in rows[:-1]:
            self.assertIs(row['accepted'], False, row['case'])
            self.assertTrue(row['error'].startswith('Invalid:'), row)
        self.assertIs(rows[-1]['helper_result'], True)
        self.assertIn({'name': 'Artificer', 'source': 'EFA'}, rows[-1]['actual_source_membership'])


if __name__ == '__main__':
    unittest.main()
