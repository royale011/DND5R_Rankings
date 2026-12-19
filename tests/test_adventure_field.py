"""Cold integration of the field child; build and execute within one scratch lifetime."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class FieldEdition(unittest.TestCase):
    def test_cold_field(self):
        env = dict(os.environ, DND5R_SOURCE_ONLY_ROSTER='1', PYTHONDONTWRITEBYTECODE='1',
                   NODE_OPTIONS='--v8-pool-size=1', UV_THREADPOOL_SIZE='1',
                   OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1', OMP_NUM_THREADS='1')
        picks = ('Rogue:3:0:0:0:0', 'Cleric:5:0:0:0:0', 'Bard:11:0:0:0:0',
                 'Rogue:17:0:0:0:0', 'Wizard:5:0:0:0:0', 'Ranger:5:0:0:0:0')
        with tempfile.TemporaryDirectory() as work:
            args = [sys.executable, '-B', '-m', 'strength.adventure.field_edition', '--work', work]
            for pick in picks:
                args.extend(('--pick', pick))
            out = Path(subprocess.check_output(args, cwd=ROOT, env=env, text=True, timeout=150).strip().splitlines()[-1])
            child = json.loads((out/'adventure/field.json').read_bytes())
            parent = out.parent/child['parent']
            jobs = 'runtime/standard/tier-adventure-days/field-trial/jobs.mjs'
            self.assertEqual(hashlib.sha256((parent/jobs).read_bytes()).hexdigest(), child['cold'][jobs])
            self.assertIn('preparedFormulas(p,0,win,fieldPlan(p,id,win),prefs[id])', (parent/jobs).read_text())
            self.assertNotIn('preparedFormulas', (out/jobs).read_text())
            for p in [out, parent]:
                manifest = (p/'manifest.json').read_bytes()
                self.assertEqual(hashlib.sha256(manifest).hexdigest(), p.name)
                self.assertEqual(json.loads(manifest), {f.relative_to(p).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest()
                                 for f in p.rglob('*') if f.is_file() and f != p/'manifest.json'})
            # A hidden dependency on a sibling import must fail this test.
            parent.rename(parent.with_name('parent-not-mounted'))
            subprocess.run(['node', '--v8-pool-size=1', 'tests/adventure_field.mjs', str(out), *picks],
                           cwd=ROOT, env=env, check=True, timeout=100)
            subprocess.run(['node','--v8-pool-size=1','--input-type=module','-e', '''
import assert from 'node:assert/strict';
const {openFieldDiagnostic}=await import(process.argv[1]+'/adventure/field_bridge.mjs');
const f=openFieldDiagnostic(process.argv[2]), r=f.run({job:6,branch:1});
assert.equal(r.mode,'isolated-local-budget');assert.equal(r.payments.length,1);
assert.equal(r.payments[0].slotRank,3);assert.equal(r.after.slots[2],1);
assert.equal(r.effects.length,1);assert(r.after.hp>r.before.hp);
''', str(out), picks[1]],cwd=ROOT,env=env,check=True,timeout=30)


if __name__ == '__main__':
    unittest.main()
