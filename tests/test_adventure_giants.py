"""Cold, source-only 2A construction and actual entry regressions."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
class Giants(unittest.TestCase):
    def test_cold_source_execution(self):
        with tempfile.TemporaryDirectory() as work:
            env={**os.environ,'DND5R_SOURCE_ONLY_ROSTER':'1','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1'}
            p=subprocess.run([sys.executable,'-B','-m','strength.adventure.giants_edition','--work',work],cwd=ROOT,env=env,text=True,stdout=subprocess.PIPE,check=True,timeout=120)
            address=Path(p.stdout.strip().splitlines()[-1]);self.assertEqual(address.parent,Path(work).resolve())
            subprocess.run(['node','tests/adventure_giants.mjs',str(address)],cwd=ROOT,env=env,check=True,timeout=240)
    def test_changed_source_requires_review(self):
        from strength.adventure import giants_edition as g
        changed=dict(g.RECORDS);f,p,_=changed['fragment'];changed['fragment']=(f,p,'0'*64)
        with patch.object(g,'RECORDS',changed),self.assertRaisesRegex(ValueError,'unreviewed Triboar source'):
            g.sources()
if __name__=='__main__':unittest.main()
