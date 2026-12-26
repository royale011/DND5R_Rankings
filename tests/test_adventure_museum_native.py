"""Real materialization, not a fixture implementing Actor or information IO."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class NativeMuseumTest(unittest.TestCase):
    def test_addressed_rogue_party(self):
        with tempfile.TemporaryDirectory() as work:
            cmd = [sys.executable, '-m', 'strength.adventure.museum_edition', '--work', work]
            for _ in range(4):
                cmd += ['--pick', 'Rogue:3:0:0:0:0']
            out = subprocess.check_output(cmd, cwd=ROOT, text=True)
            directory = Path(out.strip().splitlines()[-1])
            self.assertTrue(directory.is_relative_to(Path(work)))
            cli = json.loads(subprocess.check_output(['node', str(directory / 'museum.mjs'), '--seed', '924'], cwd=ROOT))
            self.assertEqual(cli['purpose'], 'regression-scope')
            self.assertIs(cli['publishable'], False)
            self.assertEqual(cli['edition'], directory.name)
            subprocess.run(['node', str(ROOT / 'tests/adventure_museum_native.mjs'), str(directory)], cwd=ROOT, check=True)
