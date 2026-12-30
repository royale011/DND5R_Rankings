"""Run the actual addressed episode, not a replay of hand-written objective readings."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from strength.adventure import breach_edition as edition, breach_rules
from strength.adventure.live_pilot import HERE, ROOT, sha, tree


class BreachCold(unittest.TestCase):
    def test_bad_source_refuses_before_build(self):
        group = breach_rules.GROUPS[0]
        name, suffix, digest = group[-1][0]
        bad = (*group[:-1], [(name, suffix, '0' * len(digest))])
        with patch.object(breach_rules, 'GROUPS', (bad,)):
            with self.assertRaisesRegex(ValueError, 'source object'):
                breach_rules.evidence()

    def test_cold_outcomes(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = edition.build(tmp)
            manifest = (out / 'manifest.json').read_bytes()
            self.assertEqual(sha(manifest), out.name)
            expected = {**json.loads(manifest), 'manifest.json': out.name}
            self.assertEqual(tree(out), expected)
            adv = out / 'adventure'
            binding = json.loads((adv / 'breach-binding.json').read_bytes())
            self.assertEqual(binding['rules'], breach_rules.evidence()['rules'])
            for name in edition.FILES:
                self.assertEqual((adv / name).read_bytes(), (HERE / name).read_bytes())
            parent = Path(tmp) / binding['parent']
            old = tree(parent)
            self.assertFalse((parent / 'adventure' / 'breach.mjs').exists())
            print('3D Cold:', out.name, flush=True)
            subprocess.run(['node', '--v8-pool-size=1', 'tests/adventure_breach.mjs', str(out)],
                           cwd=ROOT, check=True, timeout=90)
            self.assertEqual(tree(out), expected)
            self.assertEqual(tree(parent), old)


if __name__ == '__main__':
    unittest.main()
