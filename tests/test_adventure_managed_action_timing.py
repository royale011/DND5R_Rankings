"""Replay action timing against the real, addressed 3B edition."""
import json
import subprocess
import tempfile
import unittest

from strength.adventure import plague_edition
from strength.adventure.live_pilot import ROOT, sha, tree


class ManagedActionTiming(unittest.TestCase):
    def test_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            cold = plague_edition.build(tmp)
            raw = (cold/'manifest.json').read_bytes()
            self.assertEqual(sha(raw), cold.name)
            expected = {**json.loads(raw), 'manifest.json': cold.name}
            self.assertEqual(tree(cold), expected)
            print('Timing Cold:', cold.name, flush=True)
            cmd = ['node', '--v8-pool-size=1', 'tests/adventure_managed_action_timing.mjs', str(cold)]
            subprocess.run(cmd, cwd=ROOT, check=True, timeout=90)
            self.assertEqual(tree(cold), expected)
            # Separate TAP suite for the v2 contracts. The original eight and
            # their reporter summary remain independently replayable.
            subprocess.run(['node', '--test-reporter=tap', *cmd[1:], '--v2'], cwd=ROOT, check=True, timeout=90)
            self.assertEqual(tree(cold), expected)
