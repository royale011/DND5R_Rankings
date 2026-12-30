"""Cold native execution; no scenario result or actor is used as a fixture."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Machines(unittest.TestCase):
    def test_bounded_native_routes(self):
        with tempfile.TemporaryDirectory() as work:
            out = subprocess.check_output([sys.executable, '-m', 'strength.adventure.machines_edition', '--work', work],
                                          text=True, cwd=ROOT, env={**os.environ, 'DND5R_SOURCE_ONLY_ROSTER':'1'}, timeout=150)
            task = Path(out.strip().splitlines()[-1])
            subprocess.run(['node', 'tests/adventure_machines.mjs', str(task)], cwd=ROOT, check=True, timeout=150)


if __name__ == '__main__':
    unittest.main()
