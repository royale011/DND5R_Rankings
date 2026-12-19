"""Cold 2A rider continuation, using only the addressed source edition."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class GiantsRiders(unittest.TestCase):
    def test_rider_continuation(self):
        env = {**os.environ, 'DND5R_SOURCE_ONLY_ROSTER': '1', 'UV_THREADPOOL_SIZE': '1',
               'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1',
               'NUMEXPR_NUM_THREADS': '1'}
        with tempfile.TemporaryDirectory() as work:
            p = subprocess.run([sys.executable, '-B', '-m', 'strength.adventure.giants_edition', '--work', work],
                               cwd=ROOT, env=env, text=True, capture_output=True, check=True, timeout=120)
            address = Path(p.stdout.strip().splitlines()[-1])
            self.assertEqual(address.parent, Path(work).resolve())
            subprocess.run(['node', '--v8-pool-size=1', 'tests/adventure_giants_riders.mjs', str(address)],
                           cwd=ROOT, env=env, check=True, timeout=120)
