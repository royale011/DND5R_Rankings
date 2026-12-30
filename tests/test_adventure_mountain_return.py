"""Construct the addressed Mountain Door child from public sources and run Node."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class MountainReturn(unittest.TestCase):
    def test_cold_child(self):
        from strength.adventure.live_pilot import tree

        with tempfile.TemporaryDirectory() as work:
            env = {**os.environ, 'DND5R_SOURCE_ONLY_ROSTER': '1', 'OPENBLAS_NUM_THREADS': '1',
                   'OMP_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1', 'NUMEXPR_NUM_THREADS': '1'}
            p = subprocess.run([sys.executable, '-B', '-m', 'strength.adventure.mountain_return_edition', '--work', work],
                               cwd=ROOT, env=env, text=True, stdout=subprocess.PIPE, check=True, timeout=120)
            child = Path(p.stdout.strip().splitlines()[-1])
            self.assertEqual(child.parent, Path(work).resolve())
            binding = json.loads((child/'adventure/mountain-binding.json').read_bytes())
            parent = child.with_name(binding['returnEdition']['parent'])
            before, after = tree(parent), tree(child)
            self.assertEqual({k for k, v in before.items() if after.get(k) != v}, {
                'manifest.json', 'adventure/mountain-binding.json', 'adventure/mountain.mjs', 'adventure/mountain_turns.mjs',
            })
            self.assertEqual(set(after) - set(before), {
                'adventure/mountain_return.mjs', 'adventure/mountain_return_policy.mjs', 'adventure/mountain_bridge.mjs',
            })
            for name, address in [('mountain', parent), ('mountain_return', child), ('mountain_bridge', child)]:
                subprocess.run(['node', '--v8-pool-size=1', f'tests/adventure_{name}.mjs', str(address)],
                               cwd=ROOT, env=env, check=True, timeout=120)
            self.assertEqual(tree(parent), before)

    def test_changed_rule_refuses_child(self):
        from strength.adventure import mountain_return_rules as rules

        for name in ('Help', 'Reaction', 'Saving Throw'):
            with self.subTest(name=name):
                revisions = dict(rules.RECORDS)
                file, pointer, _ = revisions[name]
                revisions[name] = file, pointer, '0' * 64
                with patch.object(rules, 'RECORDS', revisions), self.assertRaisesRegex(ValueError, 'unreviewed Mountain Door return source'):
                    rules.bind({'refs': {}, 'spells': {}})

    def test_changed_engine_refuses_bridge_install(self):
        from strength.adventure import mountain_bridge

        with tempfile.TemporaryDirectory() as work:
            scene = Path(work)/'adventure'
            scene.mkdir()
            (scene/'mountain.mjs').write_bytes(b'unreviewed source')
            with self.assertRaisesRegex(ValueError, 'unreviewed Mountain Door bridge engine: adventure/mountain.mjs'):
                mountain_bridge.install(scene, self.fail)
            self.assertFalse((scene/'mountain_bridge.mjs').exists())
