"""Cold source, CLI and behavior checks for the opt-in 1D edition."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / 'strength/adventure'
sys.path.insert(0, str(ROOT))


def read(path):
    return json.loads(path.read_bytes())


def digest(data):
    return hashlib.sha256(data).hexdigest()


class GuardedRetreat(unittest.TestCase):
    def test_cold_source_objects(self):
        from strength.adventure import raid_retreat_rules
        from strength.adventure.live_pilot import encode

        cache = {}

        def verify(pin):
            file, pointer, expected = pin
            if file not in cache:
                cache[file] = read(ROOT / '5etools-src/data' / file)
            row = cache[file]
            for token in pointer.split('/')[1:]:
                row = row[int(token)] if isinstance(row, list) else row[token]
            self.assertEqual(digest(encode(row)), expected, (file, pointer))
            return row

        pins = read(HERE / 'raid_retreat_sources.json')
        book = verify(pins['sanctuary'])
        self.assertEqual((book['name'], book['id']), ('Sanctuary', '082'))
        foes, rescue = book['entries'][2:4]
        self.assertIn('eight minutes', str(foes))
        self.assertIn('Each kobold automatically kills one villager each round unless', str(rescue))
        self.assertIn('Eadyan Falconmoon', str(rescue))
        for name, (pin, attack) in pins['monsters'].items():
            row = verify(pin)
            self.assertEqual(row['name'], name)
            self.assertIn(row['source'], ('MM', 'HotDQ'))
            if attack:
                self.assertIn(attack, [entry['name'] for entry in row['action']])
        for name, pin in pins['rules'].items():
            with self.subTest(rule=name):
                row = verify(pin)
                self.assertEqual(row.get('source', 'XPHB' if 'book-xphb' in pin[0] else None), 'XPHB')
        models = raid_retreat_rules.verify()['monsters']
        for name, expected in {'Cultist': (9, 12, 3, [1, 6, 1]), 'Kobold': (5, 12, 4, [1, 4, 2]),
                               'Ambush Drake': (22, 13, 4, [1, 6, 1]), 'Dragonclaw': (16, 14, 5, [1, 6, 3])}.items():
            self.assertEqual(tuple(models[name][field] for field in ('hp', 'ac', 'hit', 'dice')), expected)

    def test_cold_cli_and_node(self):
        from strength.adventure.live_pilot import tree

        pools = ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS',
                 'UV_THREADPOOL_SIZE', 'BLIS_NUM_THREADS', 'RAYON_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS')
        with TemporaryDirectory(prefix='raid-retreat-cold-', dir='/tmp') as tmp:
            env = {**os.environ, **dict.fromkeys(pools, '1'), 'TMPDIR': tmp, 'DND5R_SOURCE_ONLY_ROSTER': '1',
                   'NODE_OPTIONS': '--v8-pool-size=1', 'PYTHONDONTWRITEBYTECODE': '1'}
            work = Path(tmp) / 'cold'
            output = subprocess.check_output([sys.executable, '-m', 'strength.adventure.raid_retreat_edition',
                                              '--work', str(work)], cwd=ROOT, env=env, text=True, timeout=95)
            child = Path(output.strip().splitlines()[-1])
            self.assertEqual(child.parent, work)
            binding = read(child / 'retreat.json')
            ancestor = work / binding['parent']
            self.assertEqual(binding['native'], read(ancestor / 'binding.json')['native'])
            self.assertEqual(binding['evidence']['pinsSha256'], digest((HERE / 'raid_retreat_sources.json').read_bytes()))
            for name in ('raid.mjs', 'raid_policy.mjs', 'card_contracts.mjs', 'objectives.mjs'):
                self.assertEqual((ancestor / name).read_bytes(), (HERE / name).read_bytes())
            frozen = {}
            for edition in work.iterdir():
                files = tree(edition)
                frozen[edition] = files.copy()
                self.assertEqual(files.pop('manifest.json'), edition.name)
                self.assertEqual(files, read(edition / 'manifest.json'))

            cmd = ['node', '--v8-pool-size=1']
            cli = json.loads(subprocess.check_output(cmd + [str(child / 'raid_retreat.mjs')], cwd=ROOT, env=env, timeout=25))
            self.assertIsNone(cli['formalScore'])
            self.assertEqual(cli['assessment']['value'], 1)
            self.assertEqual(cli['casualties'], {'batch1': 0, 'batch2': 0})
            for script, bundle in [('adventure_raid_retreat.mjs', child), ('adventure_raid.mjs', ancestor),
                                   ('adventure_raid_life.mjs', ancestor)]:
                subprocess.run(cmd + [str(ROOT / 'tests' / script), str(bundle)], cwd=ROOT, env=env,
                               check=True, timeout=30)
            self.assertEqual(set(work.iterdir()), set(frozen))
            for edition, hashes in frozen.items():
                self.assertEqual(tree(edition), hashes)


if __name__ == '__main__':
    unittest.main()
