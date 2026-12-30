"""Cold independent F2 review. python tools/audit_icecrown.py [--out FILE]
Exit 1 = measured rules mismatch, non-1 subprocess/assertion failures are not acceptance.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
name = 'adventure_icecrown_audit'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--out', type=Path); args = ap.parse_args()
    cpu = min(os.sched_getaffinity(0)); os.sched_setaffinity(0, {cpu})
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONPATH='', DND5R_SOURCE_ONLY_ROSTER='1', NODE_OPTIONS='--v8-pool-size=1')
    env.update({k:'1' for k in 'OMP_NUM_THREADS OPENBLAS_NUM_THREADS MKL_NUM_THREADS NUMEXPR_NUM_THREADS BLIS_NUM_THREADS VECLIB_MAXIMUM_THREADS UV_THREADPOOL_SIZE'.split()})
    start = time.monotonic()
    def run(cmd, cwd):
        return subprocess.run(cmd, cwd=cwd, env=env, check=True, text=True, stdout=subprocess.PIPE, timeout=120-(time.monotonic()-start)).stdout.strip()
    r = dict(cpu=cpu, pool=1)
    with tempfile.TemporaryDirectory(dir='/tmp') as tmp:
        t=Path(tmp); c=t/'checkout'; c.mkdir()
        for n in ('strength','docs','dpr','loot','tools','tests'):
            shutil.copytree(ROOT/n,c/n,ignore=shutil.ignore_patterns('__pycache__'))
        f=Path('.codex/skills/official-dnd-ranking-review/references/adventure-strategies.md'); (c/f).parent.mkdir(parents=True); shutil.copy2(ROOT/f,c/f)
        (c/'5etools-src').mkdir(); shutil.copytree(ROOT/'5etools-src/data',c/'5etools-src/data'); (c/'5etools-src/.git').symlink_to((ROOT/'5etools-src/.git').resolve())
        for n in ('.git','5etools-cn','data','Rankings','5etools-homebrew','5etools-unearthed-arcana','DND5e_chm','DND2014_legacy'): (c/n).symlink_to(ROOT/n)
        assert not (c/'api-review').exists() and not (c/'api-evidence').exists()
        r['englishJson']=len(list((c/'5etools-src/data').rglob('*.json')))
        files=sorted((c/'strength/adventure').glob('icecrown*'))
        files += [c/'tests'/f for f in ['test_adventure_icecrown.py','test_adventure_icecrown_boundaries.py','adventure_icecrown.mjs','adventure_icecrown_boundaries.mjs']]
        r['inputs']={str(p.relative_to(c)):sha(p) for p in files}
        r['auditInputs']={n:sha(ROOT/n) for n in ('tools/audit_icecrown.py','tests/adventure_icecrown_audit.mjs','strength/adventure/icecrown.md')}
        pack=Path(run([sys.executable,'-m','strength.adventure.icecrown_edition','--work',str(t/'build')],c).splitlines()[-1]); b=json.loads((pack/'adventure/icecrown-binding.json').read_bytes());r.update(commit=b['sourceCommit'],documents=len(b['files']),objects=len(b['refs']))
        for suite in ['adventure_icecrown','adventure_icecrown_boundaries',name]:
            raw=run(['node','tests/'+suite+'.mjs',str(pack)],c);r[suite]=json.loads(raw.splitlines()[-1])
        # In an expendable copy only: working JSON drift must not pass even with original Git objects.
        f=c/'5etools-src/data/class/class-priest.json'; f.write_bytes(f.read_bytes()+b'\n');r['sourceRejection']=run([sys.executable,'-c',"from strength.adventure.icecrown_rules import sources\ntry: sources()\nexcept ValueError as e:\n assert str(e)=='uncommitted public source: 5etools-src/data/class/class-priest.json';print(e)\nelse: raise AssertionError('accepted drift')"],c)
    r['seconds']=round(time.monotonic()-start,3)
    out=json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n';print(out,end='');
    if args.out: args.out.write_text(out)
    return int(bool(r[name]['findings']))

if __name__=='__main__': sys.exit(main())
