"""Check persistent staging without using the live measurement archive."""
import os
import shutil
import tempfile
import unittest
from uuid import uuid4
from pathlib import Path
from unittest.mock import patch

from strength.revisions import parent_stage
from strength.storage import checksum, copy_snapshot, write_json


class IndependentSnapshots(unittest.TestCase):
    def setUp(self):
        if os.name == 'nt':
            # In a restricted Windows process the owner-only ACL imposed by
            # mkdtemp can block the process itself. Inherit this user's temp ACL.
            self.root = Path(tempfile.gettempdir()) / ('5r-snapshot-' + uuid4().hex)
            self.root.mkdir()
            self.addCleanup(shutil.rmtree, self.root)
        else:
            work = tempfile.TemporaryDirectory()
            self.addCleanup(work.cleanup)
            self.root = Path(work.name)
        self.source = self.root / 'public/local/old/damage.sqlite3'
        self.source.parent.mkdir(parents=True)
        self.source.write_bytes(b'original')
        self.sha = checksum(self.source)
        self.target = self.root / 'stage/damage.sqlite3'
        self.target.parent.mkdir()

    def test_repeat_and_change_are_independent(self):
        copy_snapshot(self.source, self.target, self.sha)
        self.assertFalse(self.source.samefile(self.target))
        with patch('strength.storage.shutil.copyfile', side_effect=AssertionError):
            copy_snapshot(self.source, self.target, self.sha)
        self.target.write_bytes(b'changed')
        self.assertEqual(checksum(self.source), self.sha)
        copy_snapshot(self.source, self.target, self.sha)
        self.assertEqual(checksum(self.target), self.sha)

    def test_corrupt_copy_never_replaces_existing_or_leaves_partial_data(self):
        self.target.write_bytes(b'previous')
        with patch('strength.storage.shutil.copyfile', side_effect=lambda _, dst: dst.write_bytes(b'partial')):
            with self.assertRaises(ValueError):
                copy_snapshot(self.source, self.target, self.sha)
        self.assertEqual(self.target.read_bytes(), b'previous')
        self.assertEqual(list(self.target.parent.iterdir()), [self.target])
        with self.assertRaises(ValueError):
            copy_snapshot(self.source, self.source, self.sha)

    def test_parent_stage_detaches_legacy_links_and_refuses_modified_stage(self):
        public = self.root / 'public'
        write_json(public / 'releases/old/release.json', {
            'verification': {'complete': True},
            'files': {self.source.name: {'bytes': self.source.stat().st_size, 'sha256': self.sha}},
        })
        os.link(self.source, self.target)
        parent_stage(public, 'old', self.target.parent)
        self.assertFalse(self.source.samefile(self.target))
        self.assertEqual(checksum(self.target), self.sha)
        self.target.write_bytes(b'modified')
        with self.assertRaises(ValueError):
            parent_stage(public, 'old', self.target.parent)
        self.assertEqual(self.target.read_bytes(), b'modified')
        self.assertEqual(checksum(self.source), self.sha)
