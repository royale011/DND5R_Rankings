"""Actual source producer -> isolated kernel -> native payments and recovery."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
PICKS=['Cleric:17:0:0:0:0','Cleric:10:0:0:0:0','Cleric:20:0:0:0:0','Wizard:9:0:0:0:0','Warlock:17:0:0:0:0','Wizard:17:0:0:0:0']

class NativeEditionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='source-native-')
        cls.addClassCleanup(cls.temp.cleanup)
        args=[sys.executable,'-m','strength.adventure.native_edition','--work',cls.temp.name]
        for pick in PICKS:args+=['--pick',pick]
        out=subprocess.check_output(args,cwd=ROOT,env={**os.environ,'DND5R_SOURCE_ONLY_ROSTER':'1','PYTHONDONTWRITEBYTECODE':'1'},text=True)
        cls.edition=Path(out.strip().splitlines()[-1])
        assert cls.edition.parent==Path(cls.temp.name)
    def test_source_payments(self):
        for case in ['plane','commune','grand','grand-cooling','book','arcanum','wish']:
            with self.subTest(case=case):
                subprocess.run(['node',str(ROOT/'tests/adventure_native_payments.mjs'),str(self.edition),case],cwd=ROOT,check=True)

if __name__=='__main__':unittest.main()
