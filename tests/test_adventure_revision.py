"""Regression witnesses against the actual materialized scene module."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class RevisionTests(unittest.TestCase):
    def test_denied_rest_does_not_unlock_retry_and_old_runtime_is_immutable(self):
        with tempfile.TemporaryDirectory(prefix='adventure-revision-') as folder:
            program = '''
import hashlib,json
from pathlib import Path
from strength.function.cold_context import Cold
from strength.function.kernel import materialize as old
from strength.adventure.revision import materialize
work=Path(__import__('sys').argv[1])
def hashes(p): return {str(q.relative_to(p)):hashlib.sha256(q.read_bytes()).hexdigest() for q in p.rglob('*') if q.is_file()}
with Cold(work/'cold') as cold:
    cold.ensure_program('standard')
    base=old(cold,'standard'); before=hashes(base)
    new=materialize(cold,'standard',work/'new')
    assert materialize(cold,'standard',work/'new')==new
    assert hashes(base)==before
    print(json.dumps({'old':str(base),'new':str(new)}))
'''
            env = {**os.environ, 'DND5R_SOURCE_ONLY_ROSTER': '1', 'PYTHONDONTWRITEBYTECODE': '1'}
            paths = json.loads(subprocess.check_output([sys.executable, '-c', program, folder], cwd=ROOT, env=env))
            probe = '''
import {pathToFileURL} from 'node:url';
const {earlyScenes}=await import(pathToFileURL(process.argv[1]+'/tier-adventure-days/trial/scenes.mjs'));
const cases=[];
for(const allowed of [false,true]) {
  let attempts=0,rests=0;
  const d={lv:1,policy:2,talk:()=>false,cast:()=>null,magic:()=>null,tick:()=>{},
    check:()=>{attempts++;return false;},choices:()=>[],overnight:()=>{rests++;return allowed;}};
  const score=earlyScenes[1](d);cases.push({allowed,attempts,rests,score});
}
console.log(JSON.stringify(cases));
'''
            old = json.loads(subprocess.check_output(['node', '--input-type=module', '-e', probe, paths['old']]))
            new = json.loads(subprocess.check_output(['node', '--input-type=module', '-e', probe, paths['new']]))
            self.assertEqual(old[0]['attempts'], 2)
            self.assertEqual(new[0]['attempts'], 1)
            self.assertEqual(new[1]['attempts'], 2)
            self.assertEqual(new[0]['rests'], 1)
            self.assertEqual(new[0]['score'], [0, 0, 0, 0, 0])


if __name__ == '__main__':
    unittest.main()
