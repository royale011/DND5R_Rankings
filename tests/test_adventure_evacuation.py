"""Build in a fresh source process; exercise the addressed JS entry in Node."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Evacuation(unittest.TestCase):
    def test_actual_party_shuttle(self):
        with tempfile.TemporaryDirectory() as work:
            build = subprocess.run([sys.executable, '-m', 'strength.adventure.evacuation_edition', '--work', work],
                                   cwd=ROOT, check=True, stdout=subprocess.PIPE, text=True)
            task = Path(build.stdout.strip().splitlines()[-1])
            self.assertEqual(task.parent, Path(work).resolve())
            subprocess.run(['node', str(ROOT / 'tests/adventure_evacuation.mjs'), str(task)], cwd=ROOT, check=True)


if __name__ == '__main__':
    unittest.main()
