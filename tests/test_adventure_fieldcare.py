"""Cold regressions for the field care child and its unchanged ancestor."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from strength.adventure import field_edition, fieldcare, fieldcare_rules
from strength.adventure.live_pilot import ROOT, tree

ENV = dict(os.environ, DND5R_SOURCE_ONLY_ROSTER='1', PYTHONDONTWRITEBYTECODE='1',
           NODE_OPTIONS='--v8-pool-size=1', UV_THREADPOOL_SIZE='1', OPENBLAS_NUM_THREADS='1',
           MKL_NUM_THREADS='1', OMP_NUM_THREADS='1')
CLI = [sys.executable, '-B', '-m', 'strength.adventure.fieldcare']


class FieldCare(unittest.TestCase):
    def test_source_pins(self):
        data = fieldcare_rules.evidence()
        self.assertEqual(len(data['cells']), 16)
        self.assertEqual({(r['job'], r['branch'], r['tier']) for r in data['cells']},
                         {(j, b, t) for j in (1, 11) for b in (0, 1) for t in range(1, 5)})
        self.assertEqual(data['rules']['Healing Word']['pointer'], '/spell/180')
        self.assertEqual(data['rules']['potion']['pointer'], '/item/1672')
        self.assertTrue(all(len(s['documentSha256']) == len(s['objectSha256']) == 64
                            for s in data['rules'].values()))

    def test_cold_child(self):
        with tempfile.TemporaryDirectory() as work:
            # Build one addressed child for the four live tiers; a fifth roster
            # uses a martial medic in a separate child with no source casting.
            rosters = {t: fieldcare.roster(t) for t in range(1, 5)}
            with patch.dict(os.environ, ENV):
                path = fieldcare.build(work, rosters)
                martial = fieldcare.build(work, {1: ('Rogue:3:0:0:0:0', *rosters[1][1:])})
            card = json.loads((path/'adventure/fieldcare.json').read_bytes())
            parent = path.parent/card['parent']
            field_edition.verify(parent)
            field_edition.verify(path)
            before, child = tree(parent), tree(path)
            self.assertLessEqual(before.keys(), child.keys())
            diff = {k for k, v in child.items() if before.get(k) != v}
            self.assertEqual(diff, {'manifest.json', 'adventure/fieldcare.json', 'adventure/fieldcare.mjs',
                                    'adventure/fieldcare_policy.mjs'})
            # No ancestor or sibling import is required at execution time.
            parent.rename(parent.with_name('parent-not-mounted'))
            subprocess.run(['node', '--v8-pool-size=1', 'tests/adventure_fieldcare.mjs', str(path), str(martial)],
                           cwd=ROOT, env=ENV, check=True, timeout=65)
            self.assertEqual(tree(parent.with_name('parent-not-mounted')), before)

    def test_default_cli_and_invalid_roster(self):
        run = subprocess.run(CLI, cwd=ROOT, env=ENV, capture_output=True, check=True, timeout=65)
        report = json.loads(run.stdout)
        self.assertEqual([(r['tier'], r['cell']) for r in report['runs']],
                         [(1, c) for c in fieldcare.CELLS])
        bad = subprocess.run([*CLI, '--tier', 'all', '--pick', fieldcare.roster(1)[0]],
                             cwd=ROOT, env=ENV, capture_output=True, timeout=15)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn(b'explicit roster requires a single tier', bad.stderr)

    def test_explicit_cli_roster_and_environment(self):
        picks = ('Rogue:5:0:0:0:0', 'Fighter:5:0:0:0:0', 'Barbarian:5:0:0:0:0', 'Ranger:5:0:0:0:0')
        argv = [*CLI, '--tier', '2', '--cell', '1.0', '--stock', 'held', '--environment', 'bound']
        for pick in picks:
            argv.extend(('--pick', pick))
        run = subprocess.run(argv, cwd=ROOT, env=ENV, capture_output=True, check=True, timeout=65)
        [r] = json.loads(run.stdout)['runs']
        self.assertEqual((r['tier'], r['cell'], r['picks']), (2, '1.0', list(picks)))
        self.assertEqual(r['turns'][0]['payments'][0]['uid'], 'Potion of Healing|XDMG')
        self.assertGreater(r['final']['patients'][0]['hp'], 0)
        self.assertIsNone(r['outcomes'][0]['arrivedAt'])


if __name__ == '__main__':
    unittest.main()
