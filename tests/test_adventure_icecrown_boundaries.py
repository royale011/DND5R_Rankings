"""Cold acceptance from a temporary public checkout without review inputs."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]


class Boundaries(unittest.TestCase):
    def test_clean_snapshot(self):
        env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1',PYTHONPATH='',DND5R_SOURCE_ONLY_ROSTER='1',
                 NODE_OPTIONS='--v8-pool-size=1',**{k:'1' for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS',
                 'MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS','VECLIB_MAXIMUM_THREADS','UV_THREADPOOL_SIZE')})
        with tempfile.TemporaryDirectory() as tmp:
            checkout=Path(tmp)/'checkout';checkout.mkdir()
            for name in ('strength','docs','dpr','loot','tools','tests'):
                shutil.copytree(ROOT/name,checkout/name,ignore=shutil.ignore_patterns('__pycache__'))
            strategies=Path('.codex/skills/official-dnd-ranking-review/references/adventure-strategies.md')
            (checkout/strategies).parent.mkdir(parents=True)
            shutil.copy2(ROOT/strategies,checkout/strategies)
            # Keep Sources' in-root path check and the actual committed Git trees.
            (checkout/'5etools-src').mkdir()
            shutil.copytree(ROOT/'5etools-src/data',checkout/'5etools-src/data')
            (checkout/'5etools-src/.git').symlink_to((ROOT/'5etools-src/.git').resolve())
            for name in ('.git','5etools-cn','data','Rankings','5etools-homebrew','5etools-unearthed-arcana','DND5e_chm','DND2014_legacy'):
                (checkout/name).symlink_to(ROOT/name)
            self.assertFalse((checkout/'api-evidence').exists())
            out=subprocess.check_output([sys.executable,'-m','strength.adventure.icecrown_edition','--work',str(Path(tmp)/'build')],cwd=checkout,env=env,text=True,timeout=95)
            for suite in ('adventure_icecrown','adventure_icecrown_boundaries'):
                subprocess.run(['node','tests/'+suite+'.mjs',out.strip().splitlines()[-1]],cwd=checkout,env=env,check=True,timeout=50)


if __name__=='__main__': unittest.main()
