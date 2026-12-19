"""Cold source, content addresses, real Node behavior and the fieldorder CLI."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure import field_edition, fieldorder, fieldorder_rules
from strength.adventure.live_pilot import ROOT, encode, sha, tree
from strength.adventure.module_loot_review import at


class FieldOrder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        cls.env = dict(os.environ, DND5R_SOURCE_ONLY_ROSTER='1', PYTHONDONTWRITEBYTECODE='1',
                       NODE_OPTIONS='--v8-pool-size=1', UV_THREADPOOL_SIZE='1',
                       OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1', OMP_NUM_THREADS='1')
        child = fieldorder.build(cls.work)
        cls.data = json.loads((child/'adventure/fieldorder.json').read_bytes())
        cls.parent = cls.work/cls.data['parent']
        cls.field = json.loads((cls.parent/'adventure/field.json').read_bytes())
        cls.ancestor = cls.work/cls.field['parent']
        cls.address = child.name
        # A sibling import must fail: mount the CHILD ALONE in a new scratch root.
        cls.mount = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        cls.child = child.rename(cls.mount/child.name)

    def node(self, *args):
        return subprocess.check_output(['node', '--v8-pool-size=1', *map(str, args)],
                                       cwd=ROOT, env=self.env, text=True, timeout=60)

    def test_source_and_parent(self):
        evidence = fieldorder_rules.evidence()
        self.assertEqual(self.data['evidence'], evidence)
        rules = evidence['rules']
        for name in ('initiative', 'danger', 'feral', 'save', 'bless', 'concentration', 'guidance'):
            r = rules[name]
            raw = (ROOT/r['path']).read_bytes()
            self.assertEqual(sha(raw), r['documentSha256'])
            self.assertEqual(sha(encode(at(json.loads(raw), r['pointer']))), r['objectSha256'])
        self.assertEqual(rules['bless']['source'], 'XPHB')
        self.assertEqual(evidence['project'], self.field['project'])
        for p in (self.ancestor, self.parent, self.child):
            field_edition.verify(p)
        old, new = tree(self.parent), tree(self.child)
        self.assertEqual({key for key in new if key not in old}, {
            'adventure/fieldorder.json', 'adventure/fieldorder.mjs', 'adventure/fieldorder_policy.mjs'})
        for key in old.keys()-{'manifest.json'}:
            self.assertEqual(old[key], new[key], key)
        self.assertEqual(sha((self.ancestor/field_edition.JOBS).read_bytes()), field_edition.COLD[field_edition.JOBS])
        self.assertIn('dispatchField as result', (self.child/field_edition.JOBS).read_text())
        self.assertEqual(fieldorder.build(self.work).name, self.address)
        field_edition.verify(self.parent)
        field_edition.verify(self.ancestor)

    def test_actual_duties(self):
        output = self.node('tests/adventure_fieldorder.mjs', self.child)
        self.assertIn('exact expiry', output)

    def test_short_cli_and_replay(self):
        script = self.child/'adventure/fieldorder.mjs'
        output = self.node(script).splitlines()
        self.assertEqual(len(output), 9)
        self.assertIn('不计分', output[0])
        self.assertIn('T4  3.1→4.1', output[-1])
        raw = self.node(script, 123, '--json')
        self.assertEqual(self.node(script, 123, '--json'), raw)
        report = json.loads(raw)
        self.assertEqual(report['seed'], 123)
        self.assertEqual(report['parent'], self.parent.name)
        self.assertFalse(report['rankEligible'])
        self.assertEqual([(r['tier'], r['branch']) for r in report['rows']],
                         [(t, b) for t in range(1, 5) for b in (0, 1)])


if __name__ == '__main__':
    unittest.main()
