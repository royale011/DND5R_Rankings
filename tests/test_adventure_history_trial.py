"""Build and exercise the real isolated 6.2 child and its unmodified baseline."""
import subprocess
import sys
import tempfile
import unittest

from strength.adventure.live_pilot import ROOT


class HistoryTrial(unittest.TestCase):
    def test_controlled_history(self):
        with tempfile.TemporaryDirectory() as work:
            child = subprocess.check_output([
                sys.executable, '-B', '-m', 'strength.adventure.controlled_recheck',
                '--work', work, '--scenario', '6.2',
            ], cwd=ROOT, text=True).strip()
            subprocess.run([
                'node', '--v8-pool-size=1', str(ROOT / 'tests/adventure_history_trial.mjs'), child,
            ], check=True, cwd=work)
