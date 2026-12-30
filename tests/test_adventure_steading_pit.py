"""Cold child build and D33 continuation on real Steading turns."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from strength.adventure import steading_guide_edition, steading_guide_rules


class SteadingPit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory(prefix='steading-pit-cold-', dir='/tmp')
        cls.addClassCleanup(work.cleanup)
        cls.edition = steading_guide_edition.build(work.name)

    def run_node(self, mode):
        run = subprocess.run(['node', '--v8-pool-size=1', '--max-old-space-size=6144',
                              str(Path(__file__).with_name('adventure_steading_pit.mjs')), str(self.edition), mode],
                             env={**os.environ, 'UV_THREADPOOL_SIZE':'1'}, text=True, capture_output=True, timeout=600)
        self.assertEqual(run.returncode, 0, run.stdout+run.stderr)

    def test_split_foot_continuation(self):
        self.run_node('contrast')

    def test_local_pit_guards(self):
        self.run_node('guards')

    def test_unreviewed_escape_spell_fails_closed(self):
        with tempfile.TemporaryDirectory(dir='/tmp') as work:
            file, pointer, _ = steading_guide_rules.PINS['Dimension Door']
            with patch.dict(steading_guide_rules.PINS, {'Dimension Door': (file, pointer, '0'*64)}):
                with self.assertRaisesRegex(ValueError, 'unreviewed D33 access source'):
                    steading_guide_edition.build(work)
