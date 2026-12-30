"""Exercise the installed common-clock worker through a freshly built Session."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from strength.adventure.battle_edition import ROOT


class NativeOperationTests(unittest.TestCase):
    def test_native_own_turn_work(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, DND5R_SOURCE_ONLY_ROSTER='1')
            cmd = [sys.executable, '-m', 'strength.adventure.battle_edition', '--work', tmp]
            for cls in ('Fighter', 'Cleric', 'Wizard'):
                cmd.extend(['--pick', f'{cls}:5:0:0:0:0'])
            output = subprocess.check_output(cmd, cwd=ROOT, env=env, text=True)
            edition = Path(output.strip().splitlines()[-1])
            self.assertEqual(edition.parent, Path(tmp))
            subprocess.run(['node', str(ROOT/'tests/adventure_native_operations.mjs'), str(edition)],
                           cwd=ROOT, env=env, check=True)


if __name__ == '__main__':
    unittest.main()
