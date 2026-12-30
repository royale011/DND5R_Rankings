"""Fresh source-only native run; geometry unit fixtures are not casting evidence."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class GateTransport(unittest.TestCase):
    def test_authored_geometry(self):
        subprocess.run(['node', '--test', 'tests/adventure-gate-geometry.test.mjs'], cwd=ROOT, check=True)

    def test_addressed_native_run(self):
        with tempfile.TemporaryDirectory() as work:
            result = subprocess.run([sys.executable, '-m', 'strength.adventure.gate_edition', '--work', work],
                                    cwd=ROOT, check=True, capture_output=True, text=True)
            task = Path(result.stdout.strip().splitlines()[-1])
            self.assertEqual(task.parent, Path(work).resolve())
            subprocess.run(['node', 'tests/adventure_gate_transport.mjs', str(task)], cwd=ROOT, check=True)


if __name__ == '__main__':
    unittest.main()
