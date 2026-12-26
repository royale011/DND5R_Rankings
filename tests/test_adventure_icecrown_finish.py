"""Cold-build the child and run real Node traces against both addressed editions."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class FrostwingFinish(unittest.TestCase):
    def test_cold_frostwing(self):
        env = dict(os.environ, DND5R_SOURCE_ONLY_ROSTER='1', PYTHONDONTWRITEBYTECODE='1',
                   OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', UV_THREADPOOL_SIZE='1',
                   NODE_OPTIONS='--v8-pool-size=1')
        with tempfile.TemporaryDirectory() as work:
            out = subprocess.check_output([sys.executable, '-m', 'strength.adventure.icecrown_finish_edition',
                                           '--work', work], cwd=ROOT, env=env, text=True, timeout=100)
            child = Path(out.strip().splitlines()[-1])
            parent = Path(work)/json.loads((child/'adventure/icecrown-finish-binding.json').read_bytes())['parent']
            for name, edition in (('adventure_icecrown', parent), ('adventure_icecrown_boundaries', parent),
                                  ('adventure_icecrown', child), ('adventure_icecrown_finish', child)):
                with self.subTest(name=name, edition=edition.name):
                    subprocess.run(['node', '--v8-pool-size=1', f'tests/{name}.mjs', str(edition)],
                                   cwd=ROOT, env=env, check=True, timeout=50)


if __name__ == '__main__':
    unittest.main()
