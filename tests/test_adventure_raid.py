"""Cold default 1D build: verify the addressed parent and run both real Raid entries."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def read(path):
    return json.loads(path.read_bytes())


class Raid(unittest.TestCase):
    def test_native_sanctuary_route(self):
        pools = ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS',
                 'UV_THREADPOOL_SIZE', 'BLIS_NUM_THREADS', 'RAYON_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS')
        with tempfile.TemporaryDirectory(prefix='raid-cold-', dir='/tmp') as tmp:
            env = {**os.environ, **dict.fromkeys(pools, '1'), 'TMPDIR': tmp, 'DND5R_SOURCE_ONLY_ROSTER': '1',
                   'NODE_OPTIONS': '--v8-pool-size=1', 'PYTHONDONTWRITEBYTECODE': '1'}
            subprocess.run([sys.executable, __file__, '--worker', tmp], cwd=ROOT, env=env, check=True, timeout=115)

    def verify_manifest(self, root, *, engine):
        from strength.adventure.live_pilot import tree
        files = tree(root)
        self.assertEqual(files.pop('manifest.json'), root.name)
        self.assertEqual(read(root/'manifest.json'), files)
        inner = list(root.rglob('function-engine.json'))
        self.assertEqual(inner, [root/'runtime/standard/function-engine.json'] if engine else [])
        for manifest in inner:
            members = tree(manifest.parent)
            del members[manifest.name]
            self.assertEqual(read(manifest), members)

    def exercise(self, tmp):
        from strength.adventure import life_edition, party_battle_edition, raid_edition
        from strength.adventure.live_pilot import HERE, encode, sha, tree

        # Independent reference build. The CLI starts with an empty destination,
        # not a staged builder or a preselected parent returned by a mock.
        picks = ['Rogue:1:0:0:0:0'] * 4
        reference = life_edition.build(tmp/'reference', picks[:1])
        frozen = {p.name: tree(p) for p in reference.parent.iterdir()}
        work = tmp/'raid'
        output = subprocess.check_output([sys.executable, '-m', 'strength.adventure.raid_edition', '--work', str(work)],
                                         cwd=ROOT, text=True, timeout=45)
        child = Path(output.strip().splitlines()[-1])
        self.assertEqual(child.parent, work)
        binding = read(child/'binding.json')
        self.assertEqual(binding['native'], reference.name)
        self.assertEqual(binding['picks'], picks)
        self.assertEqual(binding['producer'], sha(Path(raid_edition.__file__).read_bytes()))
        parent = work/binding['native']
        packet = read(parent/'packet.json')
        self.assertEqual(packet['edition'], life_edition.EDITION)
        self.assertIs(packet['rankEligible'], False)
        life = read(parent/packet['lifeRules'])
        base = work/packet['partyBattleEdition']
        self.assertNotEqual(base, parent)
        self.assertEqual(read(base/'packet.json')['edition'], party_battle_edition.EDITION)
        self.assertEqual(life['parent'], base.name)
        self.assertEqual(life['edition'], packet['edition'])
        for name, hashes in frozen.items():
            self.verify_manifest(work/name, engine=True)
            self.assertEqual(tree(work/name), hashes)
        self.verify_manifest(child, engine=False)
        changed = life['changedModules']
        self.assertEqual(len(changed), 6)
        self.assertEqual({Path(rel).name for rel in changed}, set(life_edition.life_rules.PINS))
        for rel, pair in changed.items():
            self.assertEqual(pair, {'before': frozen[base.name][rel], 'after': sha((parent/rel).read_bytes())})
            self.assertNotEqual(pair['before'], pair['after'])
        self.assertEqual(life['helperSha256'], sha((parent/life['helper']).read_bytes()))
        self.assertEqual((parent/life['helper']).read_bytes(), (HERE/'life_runtime.mjs').read_bytes())
        self.assertEqual(life['producers'], {n: sha((HERE/n).read_bytes()) for n in
                                            ('life_edition.py', 'life_rules.py', 'life_rules.json')})

        modules = ('raid.mjs', 'raid_policy.mjs', 'card_contracts.mjs', 'objectives.mjs')
        self.assertEqual(set(read(child/'manifest.json')), {*modules, 'binding.json'})
        for name in modules:
            self.assertEqual((child/name).read_bytes(), (HERE/name).read_bytes())
        reviewed = party_battle_edition.reviewed
        scenes = (parent/packet['dayPath']).with_name('scenes.mjs')
        start, end = b'function raid(', b'function mountain('
        scene_pin = '536533274b67104af30c142e5e7b7bf02634a39093990f1f00d9e2c3195fc999'
        section = reviewed(scenes, start, end, scene_pin)
        card = reviewed(ROOT/raid_edition.CARD, b'### 1D', b'### 1E',
                        'f558c264f98b869398a92eab797542d3049ab7fc452242022f20198fa8dbdd7f')
        pointer = '/adventureData/0/data/1/entries/8/entries/9'
        sanctuary = read(ROOT/raid_edition.BOOK)['adventureData'][0]['data'][1]['entries'][8]['entries'][9]
        self.assertEqual(sanctuary['name'], 'Sanctuary')
        row_sha = sha(encode(sanctuary))
        self.assertEqual(row_sha, '0e7522f893d22caf62dfa0d7fbe4dfee12babbffb9cbe08f4ad2c5fda584ce61')
        self.assertEqual(binding['sources'], {scenes.relative_to(parent).as_posix()+'#raid': sha(section),
                        raid_edition.CARD: sha(card), raid_edition.BOOK+pointer: row_sha})
        # Change one byte inside the reviewed slice, never in an addressed tree.
        bad = tmp/'scenes.mjs'
        data = scenes.read_bytes().replace(b'\r\n', b'\n')
        bad.write_bytes(data.replace(section, section+b' ', 1))
        with self.assertRaisesRegex(ValueError, '^unreviewed scenes.mjs setup effects$'):
            reviewed(bad, start, end, scene_pin)

        for script in ('adventure_raid.mjs', 'adventure_raid_life.mjs'):
            subprocess.run(['node', str(ROOT/'tests'/script), str(child)], cwd=ROOT, check=True, timeout=45)
        for name, hashes in frozen.items():
            self.assertEqual(tree(work/name), hashes)
        self.verify_manifest(child, engine=False)
        print(f'Raid {child.name} -> life {parent.name} -> PartyBattle {base.name}; '
              f'{len(frozen)} parent trees unchanged; altered raid slice rejected.')


if __name__ == '__main__':
    if sys.argv[1:2] == ['--worker']:
        allowed = os.sched_getaffinity(0)
        os.sched_setaffinity(0, {4 if 4 in allowed else min(allowed)})
        Raid().exercise(Path(sys.argv[2]))
    else:
        unittest.main()
