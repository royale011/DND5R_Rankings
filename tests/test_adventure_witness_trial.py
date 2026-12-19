"""Source and rule controls plus the real controlled-recheck entry for 6.1."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure import controlled_recheck
from strength.adventure.controlled_edition import inputs
from strength.adventure.live_pilot import ROOT
from strength.adventure.witness_trial import PINS


class WitnessTrial(unittest.TestCase):
    def test_pins_are_additive_and_verified(self):
        data = inputs()
        common = data['rules'].copy()
        self.assertFalse(set(common) & PINS.keys())
        controlled_recheck.register(data, 'witness_trial', PINS)
        self.assertEqual(set(data['rules']) - common.keys(), PINS.keys())
        self.assertEqual(common, {key: data['rules'][key] for key in common})

    def test_rule_and_policy_boundaries(self):
        subprocess.run(['node', '--v8-pool-size=1', str(ROOT/'tests/adventure_witness_trial.mjs'),
                        '--mechanics'], cwd=ROOT, check=True)

    def test_generated_controlled_entry(self):
        with tempfile.TemporaryDirectory() as work:
            out = controlled_recheck.build(work, levels=(1, 7, 9, 11, 17), selected=['6.1'])
            data = json.loads((out/'adventure/controlled.json').read_bytes())
            self.assertEqual(set(data['extensions']), {'6.1'})
            self.assertFalse(data['rankEligible'])
            parent = Path(work)/data['controlledParent']
            self.assertFalse((parent/'adventure/witness_trial.mjs').exists())
            subprocess.run(['node', '--v8-pool-size=1', str(ROOT/'tests/adventure_witness_trial.mjs'),
                            str(out), str(parent)], cwd=work, check=True)
