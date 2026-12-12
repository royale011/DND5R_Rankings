"""Cold 1A regression for alternate return, using the addressed production scene."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class AmbushTransport(unittest.TestCase):
    def test_addressed_return_alternatives(self):
        with tempfile.TemporaryDirectory() as work:
            env = {**os.environ, 'DND5R_SOURCE_ONLY_ROSTER': '1', 'OPENBLAS_NUM_THREADS': '1',
                   'OMP_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1', 'NUMEXPR_NUM_THREADS': '1'}
            built = subprocess.run([sys.executable, '-B', '-m', 'strength.adventure.ambush_edition', '--work', work],
                                   cwd=ROOT, env=env, text=True, capture_output=True, timeout=90)
            self.assertEqual(built.returncode, 0, built.stderr)
            edition = Path(built.stdout.strip().splitlines()[-1])
            subprocess.run(['node', '--v8-pool-size=1', 'tests/adventure_ambush_transport.mjs', str(edition)],
                           cwd=ROOT, env=env, check=True, timeout=90)
