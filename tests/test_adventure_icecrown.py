"""One real Cold build and its Node regression in the same scratch lifetime."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Frostwing(unittest.TestCase):
    def test_f2(self):
        env = dict(os.environ, DND5R_SOURCE_ONLY_ROSTER='1', PYTHONDONTWRITEBYTECODE='1',
                   OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1',
                   NUMEXPR_NUM_THREADS='1', UV_THREADPOOL_SIZE='1', NODE_OPTIONS='--v8-pool-size=1')
        with tempfile.TemporaryDirectory() as work:
            out = subprocess.check_output([sys.executable,'-m','strength.adventure.icecrown_edition','--work',work],
                                          cwd=ROOT,env=env,text=True,timeout=95)
            subprocess.run(['node','tests/adventure_icecrown.mjs',out.strip().splitlines()[-1]],
                           check=True,cwd=ROOT,env=env,timeout=55)


if __name__=='__main__': unittest.main()
