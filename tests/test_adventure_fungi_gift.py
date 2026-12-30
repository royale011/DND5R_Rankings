"""Cold conditional 1B cases, using the real addressed Seagrow edition."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class FungiGift(unittest.TestCase):
    def test_conditional_day(self):
        with tempfile.TemporaryDirectory() as work:
            env = {**os.environ, 'DND5R_SOURCE_ONLY_ROSTER': '1',
                   **{name: '1' for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS',
                                             'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS')}}
            result = subprocess.run(
                [sys.executable, '-B', '-m', 'strength.adventure.fungi_edition', '--work', work],
                cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True, check=True, timeout=90,
            )
            edition = Path(result.stdout.strip().splitlines()[-1])
            self.assertEqual(edition.parent, Path(work).resolve())
            self.assertRegex(edition.name, r'^[a-f0-9]{64}$')
            subprocess.run(['node', '--v8-pool-size=1', 'tests/adventure_fungi_gift.mjs', edition],
                           cwd=ROOT, env=env, check=True, timeout=90)
