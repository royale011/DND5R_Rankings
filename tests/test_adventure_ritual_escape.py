"""Cold child of the addressed 3E source party, with no repo writes."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from strength.adventure import ritual_edition
from strength.adventure.live_pilot import tree

ROOT = Path(__file__).resolve().parents[1]


class RitualEscape(unittest.TestCase):
    def test_child_and_unchanged_parent(self):
        env = {**os.environ, 'DND5R_SOURCE_ONLY_ROSTER': '1', 'PYTHONDONTWRITEBYTECODE': '1'}
        with tempfile.TemporaryDirectory() as work:
            def build(module):
                output = subprocess.check_output([sys.executable, '-m', module, '--work', work],
                                                 cwd=ROOT, env=env, text=True, timeout=90)
                return Path(output.strip().splitlines()[-1])

            parent = build(ritual_edition.__name__)
            frozen = tree(parent)
            child = build('strength.adventure.ritual_escape_edition')
            self.assertNotEqual(child, parent)
            binding = json.loads((child/'adventure/ritual-escape-binding.json').read_bytes())
            self.assertEqual(binding['parent'], parent.name)
            self.assertEqual(tree(parent), frozen)
            for name in ('objectives.mjs', 'card_contracts.mjs', 'ritual-binding.json'):
                self.assertEqual((parent/'adventure'/name).read_bytes(), (child/'adventure'/name).read_bytes())
            for script, edition in [('adventure_ritual.mjs', parent), ('adventure_ritual.mjs', child),
                                    ('adventure_ritual_escape.mjs', child)]:
                subprocess.run(['node', '--v8-pool-size=1', 'tests/'+script, str(edition)],
                               cwd=ROOT, check=True, timeout=90)
            self.assertEqual(tree(parent), frozen)


if __name__ == '__main__':
    unittest.main()
