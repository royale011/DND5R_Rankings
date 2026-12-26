"""Real 1B Command payment, next-turn effect and actual component boundaries."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure import fungi_edition, command_rules
from strength.adventure.live_pilot import ROOT, sha, tree


class Command(unittest.TestCase):
    def test_source_payment_and_next_target_turn(self):
        with tempfile.TemporaryDirectory() as work:
            out = fungi_edition.build(work)
            binding = json.loads((out/'adventure/fungi-binding.json').read_bytes())
            self.assertEqual(binding['commandSource'], command_rules.command_source())
            self.assertEqual(binding['commandSource']['boundWords'], ['Drop', 'Halt'])
            frozen = tree(out)
            subprocess.run(['node', 'tests/adventure_command.mjs', str(out)], cwd=ROOT, check=True, timeout=90)
            self.assertEqual(tree(out), frozen)
            manifest = (out/'manifest.json').read_bytes()
            self.assertEqual(out.name, sha(manifest))
            self.assertEqual(tree(out), {**json.loads(manifest), 'manifest.json':out.name})


if __name__ == '__main__':
    unittest.main()
