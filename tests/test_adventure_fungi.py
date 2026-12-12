"""Cold public-source tests for the bounded 1B B6/receipt route."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Fungi(unittest.TestCase):
    def test_addressed_seagrow_caves(self):
        with tempfile.TemporaryDirectory() as work:
            env = {**os.environ, 'DND5R_SOURCE_ONLY_ROSTER': '1',
                   'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1',
                   'MKL_NUM_THREADS': '1', 'NUMEXPR_NUM_THREADS': '1'}
            result = subprocess.run(
                [sys.executable, '-B', '-m', 'strength.adventure.fungi_edition', '--work', work],
                cwd=ROOT, env=env,
                text=True, stdout=subprocess.PIPE, check=True, timeout=90,
            )
            edition = Path(result.stdout.strip().splitlines()[-1])
            self.assertEqual(edition.parent, Path(work).resolve())
            self.assertRegex(edition.name, r'^[a-f0-9]{64}$')
            subprocess.run(['node', 'tests/adventure_fungi.mjs', edition],
                           cwd=ROOT, env=env, check=True, timeout=90)


if __name__ == '__main__':
    unittest.main()
