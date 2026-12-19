"""Registration order must be stable before serialization, not just after sorting JSON keys."""
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
WARLOCK_LEVELS = (3, 11, 16, 17, 20)
# Do not use the CLI's sort_keys=True JSON as a substitute for the stamped object.
PROJECT = '''
import sys
from strength.adventure.source_access import build, stamp
from strength.function.core import packed
p = build(sys.argv[1], int(sys.argv[2]))
print(stamp(p), flush=True)
sys.stdout.buffer.write(packed(p).encode())
'''


class SourceOrderTests(unittest.TestCase):
    def test_complete_projections_across_processes(self):
        cases = [('Warlock', level) for level in WARLOCK_LEVELS] + [('Wizard', 9), ('Cleric', 5)]
        for cls, level in cases:
            first = None
            for seed in ('0', '1', '42'):
                with self.subTest(cls=cls, level=level, seed=seed):
                    raw = subprocess.check_output([sys.executable, '-B', '-c', PROJECT, cls, str(level)],
                        cwd=ROOT, env={**os.environ, 'PYTHONHASHSEED': seed, 'DND5R_SOURCE_ONLY_ROSTER': '1'})
                    digest, packet = raw.split(b'\n', 1)
                    if first is None:
                        first = digest, packet
                    else:
                        self.assertEqual(digest, first[0])
                        self.assertTrue(packet == first[1], 'complete packed projection differs')

    def test_warlock_acquisitions_match_the_selected_input_and_prints(self):
        from strength.adventure import inputs, source_access
        from strength.adventure.party_edition import read_ref

        with patch.dict(os.environ, DND5R_SOURCE_ONLY_ROSTER='1'):
            for level in WARLOCK_LEVELS:
                projection = source_access.build('Warlock', level)
                selected = inputs.produce('Warlock', level)
                self.assertEqual(source_access.stamp(selected), projection['input_sha256'])
                sources = {r['sourceId']: r for r in projection['sources']}
                for f, row in zip(projection['profiles'], selected['profiles'], strict=True):
                    self.assertEqual(f['weight'], row['weight'])
                    for a, p in zip(f['alternatives'], row['alternatives'], strict=True):
                        with self.subTest(level=level, family=a['family'], alternative=a['alternative']):
                            self.assertEqual(a['profile_sha256'], source_access.stamp(p))
                            grants = [g for g in a['planner']['grants'] if g['acquisition'] == 'acquired']
                            self.assertEqual({g['resource'] for g in grants}, set(p['known']))
                            self.assertCountEqual(a['learnedSlots'], p['releasable'])
                            self.assertCountEqual(a['planner']['profile']['arcanum'], p['arcanum'])
                            arc = [g['resource'] for g in grants if a['grantBasis'][g['id']] == 'fixed-arcanum'
                                   and g['route'] == 'direct']
                            self.assertCountEqual(arc, p['arcanum'])
                            for n in p['known']:
                                pr = a['prints'][n]
                                ref = pr['sourceRef']
                                self.assertEqual(sources[ref['sourceId']], ref)
                                obj = read_ref(ref)
                                self.assertEqual((obj['name'], obj['source'], obj['level']), (n, pr['source'], pr['rank']))

    def test_mapped_book_replacement_remains_an_acquisition(self):
        from strength.adventure.source_access import build

        with patch.dict(os.environ, DND5R_SOURCE_ONLY_ROSTER='1'):
            packet = build('Wizard/Theurgy/Life Domain/XPHB', 3)
        alternatives = [a for f in packet['profiles'] for a in f['alternatives']]
        self.assertTrue(alternatives)
        for a in alternatives:
            self.assertEqual(a['mapping']['domainIdentity'], 'Cleric/Life Domain/XPHB')
            journal = a['mappedBookEvidence']['replacements']
            self.assertEqual([(r['level'], r['removed'], r['resource']) for r in journal],
                             [(3, 'Misty Step', 'Bless')])
            self.assertIn('Bless', a['planner']['profile']['longBook'])
            self.assertNotIn('Bless', a['planner']['alwaysPrepared'])


if __name__ == '__main__':
    unittest.main()
