"""Cold-source 1A build and persistent native route regressions (not a rate sample)."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from strength.adventure import ambush_edition

ROOT = Path(__file__).resolve().parents[1]


class Ambush(unittest.TestCase):
    def test_reviewed_prints_fail_closed(self):
        data = ambush_edition.sources()
        self.assertEqual(data['monsters']['Goblin']['source'], 'MM')
        self.assertEqual(data['monsters']['Goblin Boss']['hp'], 21)
        self.assertEqual(data['monsters']['guide']['source'], 'PaBTSO')
        self.assertEqual(data['monsters']['guide']['ac'], 10)
        self.assertEqual(data['monsters']['guide']['hp'], 27)
        self.assertEqual(data['monsters']['Commoner']['strength'], 10)
        path, pointer, _ = ambush_edition.RECORDS['h6']
        self.assertIn('pabtso', path)
        with patch.dict(ambush_edition.RECORDS, {'h6': (path, pointer, '0' * 64)}):
            with self.assertRaisesRegex(ValueError, 'unreviewed 1A source'):
                ambush_edition.sources()

    def test_addressed_pa_below_road_and_hostage(self):
        with tempfile.TemporaryDirectory() as work:
            env = {**os.environ, 'DND5R_SOURCE_ONLY_ROSTER': '1',
                   'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1',
                   'MKL_NUM_THREADS': '1', 'NUMEXPR_NUM_THREADS': '1'}
            run = subprocess.run([sys.executable, '-B', '-m', 'strength.adventure.ambush_edition',
                                  '--work', work], cwd=ROOT, env=env, text=True,
                                 stdout=subprocess.PIPE, check=True, timeout=90)
            edition = Path(run.stdout.strip().splitlines()[-1])
            self.assertEqual(edition.parent, Path(work).resolve())
            self.assertRegex(edition.name, r'^[a-f0-9]{64}$')
            binding = json.loads((edition/'adventure/ambush-binding.json').read_bytes())
            self.assertEqual(set(binding['picks']), {'1', '2'})
            self.assertNotIn('wizard-spellcasting', binding['refs'])
            for profile in binding['qualified'].values():
                self.assertNotIn('wizardFocusGrants', profile,
                                 'a shared chassis proof must not import another scene material authority')
            self.assertTrue((edition.parent/binding['base']/'manifest.json').is_file())
            subprocess.run(['node', 'tests/adventure_ambush.mjs', str(edition)],
                           cwd=ROOT, env=env, check=True, timeout=90)
            subprocess.run(['node', 'tests/adventure_ambush_policy.mjs', str(edition)],
                           cwd=ROOT, env=env, check=True, timeout=90)
            subprocess.run(['node', 'tests/adventure_ambush_healing.mjs', str(edition)],
                           cwd=ROOT, env=env, check=True, timeout=90)


if __name__ == '__main__':
    unittest.main()
