"""Build an actual six-member party through the cold CLI, then transact on it."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class BaseCasterTransactions(unittest.TestCase):
    def test_source_selected_actors(self):
        picks = [f'{cls}:10:0:0:0:0' for cls in ('Bard', 'Druid', 'Sorcerer', 'Paladin', 'Ranger', 'Artificer')]
        with tempfile.TemporaryDirectory() as work:
            cmd = [sys.executable, '-m', 'strength.adventure.party_edition', '--work', work]
            for pick in picks:
                cmd.extend(('--pick', pick))
            edition = subprocess.check_output(cmd, cwd=ROOT, text=True,
                env={**os.environ, 'DND5R_SOURCE_ONLY_ROSTER':'1'}).strip()
            subprocess.run(['node', 'tests/adventure_base_casters.mjs', edition, *picks], cwd=ROOT, check=True)
