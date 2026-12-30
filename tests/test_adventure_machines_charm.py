"""2B 新增工坊守卫执行，用现行生命规则包冷构建。"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class MachinesCharm(unittest.TestCase):
    def test_workshop_guard(self):
        with tempfile.TemporaryDirectory(dir='/tmp') as work:
            pools = ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS',
                     'UV_THREADPOOL_SIZE', 'BLIS_NUM_THREADS', 'RAYON_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS')
            env = {**os.environ, **dict.fromkeys(pools, '1'), 'DND5R_SOURCE_ONLY_ROSTER': '1',
                   'PYTHONDONTWRITEBYTECODE': '1', 'NODE_OPTIONS': '--v8-pool-size=1', 'TMPDIR': work}
            out = subprocess.check_output([sys.executable, '-B', '-m', 'strength.adventure.machines_edition', '--work', work],
                                          cwd=ROOT, env=env, text=True, timeout=150)
            subprocess.run(['node', '--v8-pool-size=1', str(ROOT/'tests/adventure_machines_charm.mjs'), out.splitlines()[-1]],
                           cwd=ROOT, env=env, check=True, timeout=90)


if __name__ == '__main__':
    unittest.main()
