"""Cold + Node regressions. Each worker owns a single CPU, one pool thread and a fresh /tmp."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def worker(mode):
    from strength.adventure import giants_edition, life_edition
    from strength.adventure.live_pilot import HERE, encode, sha, tree, write
    from strength.adventure.native_edition import once

    def node(path, edition, *args):
        assert sha((edition/'manifest.json').read_bytes()) == edition.name
        return json.loads(subprocess.check_output(['node', '--v8-pool-size=1', str(ROOT/'tests'/path),
                          str(edition), *args], cwd=ROOT, text=True, timeout=100))

    with tempfile.TemporaryDirectory(prefix='life-cold-', dir='/tmp') as tmp:
        if mode == 'parent':
            out = life_edition.build(tmp, [f'{c}:19:0:0:0:0' for c in life_edition.parent.BASE])
            print(json.dumps(node('adventure_life.mjs', out)))
            return
        # Controlled interoperability rehearsal ONLY: no change of the Giants
        # builder or its parent. Exercise the very same first missile + burst
        # on both sides using the independent, read-only 2A (not parent) probe.
        old = giants_edition.build(tmp)
        frozen = tree(old)
        before = node('adventure_life_giants_witness.mjs', old, '2A')
        dest = Path(tmp)/'rehearsal'
        shutil.copytree(old, dest)
        (dest/'manifest.json').unlink()
        path = dest/'adventure/giants_turns.mjs'
        b = path.read_bytes()
        # The rider hooks live in the derived module. Keep both ancestors
        # pinned before modifying just the local zero-HP handler in scratch.
        assert sha((HERE/'giants_turns.mjs').read_bytes()) == '30800eaa4ad747f7e7b6bca28e6d3c4e43031c0efc6709447ed610b1c7e7288c'
        assert sha(b) == 'd375e83b7304c96d2bcdf6e3c80ba2953c3981e224ae84a76003f9b48c485062'
        b = once(b, b'   if(a.hp===0){\n    // Accepted XPHB',
                 b'   if(target.pc!==undefined&&a.hp===0)injureAtZero(a,n,critical);\n   else if(a.hp===0){\n    // Accepted XPHB')
        path.write_bytes(b"import {injureAtZero} from './life_runtime.mjs';\n" + b)
        write(path.with_name('life_runtime.mjs'), (HERE/'life_runtime.mjs').read_bytes())
        manifest = encode(tree(dest)); out = Path(tmp)/sha(manifest)
        write(dest/'manifest.json', manifest); dest.rename(out)
        after = node('adventure_life_giants_witness.mjs', out, '2A')
        for key in ['initial', 'cast', 'burst', 'save', 'hit', 'before', 'after']:
            assert after[key] == before[key], key
        assert after['cast']['rank'] == 1 and after['cast']['darts'] == [4, 4, 4]
        assert after['hit']['amount'] == after['burst']['raw'] == 12
        assert after['hit']['after']['temp'] == 88 and after['hit']['after']['failures'] == 1
        assert after['before'][0] == 4 and after['after'] == [3, *after['before'][1:]]
        assert tree(old) == frozen
        print(json.dumps(dict(localParent=old.name, rehearsal=out.name, hit=after['hit'])))


class LifeEdition(unittest.TestCase):
    def run_worker(self, mode):
        env = {**os.environ, 'PYTHONHASHSEED':'0', **dict.fromkeys(('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS',
               'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'UV_THREADPOOL_SIZE',
               'BLIS_NUM_THREADS', 'RAYON_NUM_THREADS'), '1')}
        subprocess.run([sys.executable, __file__, '--worker', mode], env=env, check=True, timeout=115)

    def test_life(self):
        self.run_worker('parent')

    def test_giants_first_burst(self):
        self.run_worker('2A')


if __name__ == '__main__':
    if sys.argv[1:2] == ['--worker']:
        allowed = os.sched_getaffinity(0)
        os.sched_setaffinity(0, {2 if 2 in allowed else min(allowed)})
        worker(sys.argv[2])
    else:
        unittest.main()
