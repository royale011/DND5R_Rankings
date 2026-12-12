import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure import condition_trial, controlled_edition, controlled_recheck
from strength.adventure.live_pilot import ROOT, encode, tree


class ConditionTrial(unittest.TestCase):
    def run_js(self, *arguments):
        subprocess.run(['node', '--v8-pool-size=1', str(ROOT/'tests/adventure_condition_trial.mjs'),
                        *map(str, arguments)], cwd=ROOT, check=True, timeout=110)

    def test_reviewed_prints_and_policy(self):
        data = controlled_edition.inputs()
        controlled_recheck.register(data, 'condition_trial', condition_trial.PINS)
        self.assertEqual(len(data['tasks']), 176)
        self.assertEqual(data['rules']['condition:Paralyzed']['row']['source'], 'XPHB')
        self.assertEqual(data['rules']['condition:Stunned']['row']['source'], 'XPHB')
        self.assertEqual(data['rules']['Power Word Heal']['row']['source'], 'XPHB')
        with self.assertRaisesRegex(ValueError, 'unreviewed controlled source'):
            controlled_recheck.register(data, 'condition_trial', {
                'wrong-print': ('conditionsdiseases.json', '/condition/16',
                                condition_trial.PINS['condition:Paralyzed'][2])})
        with tempfile.TemporaryDirectory() as work:
            evidence = Path(work)/'rules.json'
            evidence.write_bytes(encode(data))
            self.run_js('sources', evidence)

    def test_generated_controlled_entry_and_parent(self):
        with tempfile.TemporaryDirectory() as work:
            out = controlled_recheck.build(work, selected=['1.2'])
            evidence = json.loads((out/'adventure/controlled.json').read_bytes())
            parent = Path(work)/evidence['controlledParent']
            self.assertEqual(set(evidence['extensions']), {'1.2'})
            snapshots = {p: tree(p) for p in (out, parent)}
            for path, snapshot in snapshots.items():
                self.assertEqual(snapshot['manifest.json'], path.name)
                self.assertEqual(json.loads((path/'manifest.json').read_bytes()),
                                 {k: v for k, v in snapshot.items() if k != 'manifest.json'})
            self.assertFalse((parent/'adventure/condition_trial.mjs').exists())
            self.run_js('bundle', out, parent)
            self.assertEqual({p: tree(p) for p in snapshots}, snapshots)


if __name__ == '__main__':
    unittest.main()
