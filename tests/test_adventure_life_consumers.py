"""Cold default builds and same-Actor life checks for migrated consumers."""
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


class LifeConsumers(unittest.TestCase):
    def test_default_machines(self):
        self.cold('machines')

    def test_default_ritual(self):
        self.cold('ritual')

    def cold(self, scene):
        pools = ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS',
                 'UV_THREADPOOL_SIZE', 'BLIS_NUM_THREADS', 'RAYON_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS')
        with tempfile.TemporaryDirectory(prefix=f'{scene}-life-', dir='/tmp') as tmp:
            env = {**os.environ, **dict.fromkeys(pools, '1'), 'DND5R_SOURCE_ONLY_ROSTER': '1',
                   'TMPDIR': tmp, 'NODE_OPTIONS': '--v8-pool-size=1', 'PYTHONDONTWRITEBYTECODE': '1'}
            subprocess.run([sys.executable, '-B', __file__, '--worker', scene, tmp],
                           cwd=ROOT, env=env, check=True, timeout=100)

    def checked_tree(self, directory, *, engine):
        from strength.adventure.live_pilot import tree
        files = tree(directory)
        self.assertEqual(files, dict(read(directory/'manifest.json'), **{'manifest.json': directory.name}))
        manifests = list(directory.rglob('function-engine.json'))
        self.assertEqual(manifests, [directory/'runtime/standard/function-engine.json'] if engine else [])
        for manifest in manifests:
            inner = tree(manifest.parent)
            del inner[manifest.name]
            self.assertEqual(read(manifest), inner)
        return files

    def exercise(self, scene, tmp):
        from strength.adventure import life_edition, machines_edition, party_battle_edition, ritual_edition
        from strength.adventure.live_pilot import HERE, sha, tree

        builder = {'machines': machines_edition, 'ritual': ritual_edition}[scene]
        # Independent reference tree; the actual CLI gets a new work directory.
        reference = life_edition.build(tmp/'reference', builder.DEFAULT)
        ancestors = {p.name: tree(p) for p in reference.parent.iterdir()}
        work = tmp/'default'
        out = subprocess.check_output([sys.executable, '-B', '-m', builder.__name__, '--work', str(work)],
                                      cwd=ROOT, text=True, timeout=50)
        child = Path(out.strip().splitlines()[-1])
        self.assertEqual(child.parent, work)
        ritual = scene == 'ritual'
        binding = read(child/('adventure/ritual-binding.json' if ritual else 'binding.json'))
        self.assertEqual(binding['picks'], builder.DEFAULT)
        parent = work/binding['base' if ritual else 'native']
        self.assertEqual(parent.name, reference.name)
        packet = read(parent/'packet.json')
        self.assertEqual(packet['edition'], life_edition.EDITION)
        self.assertIs(packet['rankEligible'], False)
        original = work/packet['partyBattleEdition']
        self.assertNotEqual(original, parent)
        original_packet = read(original/'packet.json')
        self.assertEqual(original_packet['edition'], party_battle_edition.EDITION)
        life = read(parent/packet['lifeRules'])
        self.assertEqual(life['parent'], original.name)
        self.assertEqual(set(ancestors), {original_packet['partyEdition'], original.name, parent.name})
        published = self.checked_tree(child, engine=ritual)
        runtime = child if ritual else parent
        if ritual:
            # Keep the parent's life evidence and the child's separate, exact combat port.
            self.assertEqual(read(child/packet['lifeRules']), life)
            combat = packet['combatPath']
            before = (parent/combat).read_bytes()
            self.assertEqual(sha(before), life['changedModules'][combat]['after'])
            self.assertEqual((child/combat).read_bytes(), ritual_edition.port(before))
            self.assertEqual(binding['combatPort'], dict(path=combat, before=sha(before), after=published[combat]))
            for name in [*life['changedModules'], life['helper']]:
                if name != combat:
                    self.assertEqual(published[name], ancestors[parent.name][name], name)
        # The scene's actual effect code is copied unchanged.
        script_dir = child/'adventure' if ritual else child
        scripts = ('ritual.mjs', 'ritual_turns.mjs') if ritual else ('machines.mjs', 'machines_policy.mjs')
        for name in scripts:
            self.assertEqual((script_dir/name).read_bytes(), (HERE/name).read_bytes())
        subprocess.run(['node', '--v8-pool-size=1', str(ROOT/'tests/adventure_life_consumers.mjs'),
                        scene, str(child), str(runtime)], cwd=ROOT, check=True, timeout=35)
        self.assertEqual(self.checked_tree(child, engine=ritual), published)
        for name, hashes in ancestors.items():
            self.assertEqual(self.checked_tree(work/name, engine=True), hashes)


if __name__ == '__main__':
    if sys.argv[1:2] == ['--worker']:
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        LifeConsumers().exercise(sys.argv[2], Path(sys.argv[3]))
    else:
        unittest.main()
