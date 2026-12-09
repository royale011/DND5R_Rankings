"""Actual source-bound T1 rescue, with structural variants and native contact."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Raid(unittest.TestCase):
    def test_native_sanctuary_route(self):
        with tempfile.TemporaryDirectory() as work:
            out = subprocess.check_output([sys.executable, '-m', 'strength.adventure.raid_edition', '--work', work],
                text=True, cwd=ROOT, env={**os.environ, 'DND5R_SOURCE_ONLY_ROSTER':'1'}, timeout=150)
            task = out.strip().splitlines()[-1]
            subprocess.run(['node', 'tests/adventure_raid.mjs', task], cwd=ROOT, check=True, timeout=120)


if __name__ == '__main__':
    unittest.main()
