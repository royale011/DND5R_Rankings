import json
from pathlib import Path
import shutil
import tempfile
import unittest

from strength.release import publish
from strength.storage import checksum,write_json
from strength.transfer_release import install,pack
from strength.reviews.formatting import visible


class PublicationTests(unittest.TestCase):
    def test_presentation_does_not_ignore_real_edits(self):
        a='| hit | -2.50 |\n\n- **13级`术式`：原条件。**\n'
        b='| hit | \\-2.50 |\n\n- **13级**`术式`**：原条件。**\n'
        self.assertEqual(visible(a),visible(b))
        for changed in (b.replace('2.50','2.49'),b.replace('原条件','新条件'),b.replace('术式','另一术式')):
            self.assertNotEqual(visible(a),visible(changed))

    def test_minimal_transfer_retains_parent_and_allows_idempotent_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);source=p/'pc';remote=p/'worker';stage=p/'stage';stage.mkdir()
            (stage/'same').write_bytes(b'unchanged');(stage/'edit').write_bytes(b'old')
            prev=publish(stage,'old',root=source,names=['same','edit'],verification={'complete':True})
            shutil.copytree(source,remote);(stage/'edit').write_bytes(b'corrected')
            current=publish(stage,'new',root=source,names=['same','edit'],
                     verification={'complete':True,'revision':{'parent':'old','parent_manifest_sha256':checksum(prev),
                                                                'changed_files':{'edit':checksum(stage/'edit')}}})
            delta=p/'delta.tar';meta=pack(source,'old','new',delta);self.assertEqual(meta['new_blocks'],1)
            with self.assertRaises(ValueError):install(remote,delta,'0'*64)
            self.assertEqual(json.loads((remote/'current.json').read_bytes())['release'],'old')
            for _ in range(2):
                audit=install(remote,delta,checksum(current))
                self.assertEqual(audit['changed_files_verified'],1);self.assertTrue(audit['parent_manifest_preserved'])
            self.assertEqual((remote/'current.json').read_bytes(),(source/'current.json').read_bytes())
