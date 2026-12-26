"""Run the 0.3 extension alone, through the actual controlled entry."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure import controlled_recheck
from strength.adventure.live_pilot import ROOT


class FocusTrial(unittest.TestCase):
    def test_focus_trial(self):
        with tempfile.TemporaryDirectory() as work:
            edition = controlled_recheck.build(Path(work), selected=['0.3'])
            subprocess.run(['node', '--v8-pool-size=1', str(ROOT/'tests/adventure_focus_trial.mjs'),
                            str(edition)], cwd=work, check=True)
