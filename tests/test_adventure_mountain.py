"""Cold public-source construction and real native 1E entry regressions."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]


class Mountain(unittest.TestCase):
    def test_cold_source_route(self):
        with tempfile.TemporaryDirectory() as work:
            env={**os.environ,'DND5R_SOURCE_ONLY_ROSTER':'1','OPENBLAS_NUM_THREADS':'1',
                 'OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1'}
            p=subprocess.run([sys.executable,'-B','-m','strength.adventure.mountain_edition','--work',work],
                cwd=ROOT,env=env,text=True,stdout=subprocess.PIPE,check=True,timeout=120)
            edition=Path(p.stdout.strip().splitlines()[-1])
            self.assertEqual(edition.parent,Path(work).resolve())
            subprocess.run(['node','tests/adventure_mountain.mjs',str(edition)],cwd=ROOT,env=env,check=True,timeout=120)

    def test_changed_source_requires_review(self):
        from strength.adventure import mountain_edition as m
        changed=dict(m.RECORDS);f,p,_=changed['sentries'];changed['sentries']=(f,p,'0'*64)
        with patch.object(m,'RECORDS',changed), self.assertRaisesRegex(ValueError,'unreviewed Mountain Door source'):
            m.sources()


if __name__=='__main__':
    unittest.main()
