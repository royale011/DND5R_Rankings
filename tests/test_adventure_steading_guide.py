"""Cold addressed copy, real node Session, no repository writes."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from strength.adventure import steading_guide_edition, steading_guide_rules
from strength.adventure.live_pilot import sha, tree


class SteadingGuide(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory(prefix='steading-d33-cold-', dir='/tmp')
        cls.addClassCleanup(work.cleanup)
        cls.edition = steading_guide_edition.build(work.name)

    def run_node(self, mode):
        run = subprocess.run(['node', '--v8-pool-size=1', '--max-old-space-size=6144',
                              str(Path(__file__).with_name('adventure_steading_guide.mjs')), str(self.edition),mode],
                             env={**os.environ, 'UV_THREADPOOL_SIZE':'1'}, text=True, capture_output=True, timeout=600)
        self.assertEqual(run.returncode, 0, run.stdout+run.stderr)

    def test_cold_native_access_and_custody(self):
        binding = json.loads((self.edition/'adventure/steading-guide-binding.json').read_bytes())
        parent = self.edition.parent/binding['parent']
        parent_manifest = (parent/'manifest.json').read_bytes()
        self.assertEqual(parent.name, sha(parent_manifest))
        self.assertEqual(json.loads(parent_manifest), {k:v for k,v in tree(parent).items() if k!='manifest.json'})
        self.assertFalse((parent/'adventure/steading_guide.mjs').exists())
        self.assertEqual((self.edition/'adventure/session.mjs').read_bytes(), (parent/'adventure/session.mjs').read_bytes())
        self.run_node('complete')

    def test_failed_shim(self):
        self.run_node('fall')

    def test_forward_warning(self):
        self.run_node('variants')

    def test_independent_split_departures(self):
        self.run_node('split')

    def test_unreviewed_source_fails_closed(self):
        file, pointer, _ = steading_guide_rules.PINS['pit-and-cask']
        with patch.dict(steading_guide_rules.PINS, {'pit-and-cask': (file, pointer, '0'*64)}):
            with self.assertRaisesRegex(ValueError, 'unreviewed D33 access source'):
                steading_guide_rules.evidence()
