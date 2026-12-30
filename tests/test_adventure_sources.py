import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from strength.adventure.source_inventory import SourceReader, pointer
from strength.resources.schema import digest


class AdventureSourceTests(unittest.TestCase):
    def test_exact_rule_evidence_and_changed_text_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);obj={'spell':[{'name':'Signal','time':1}]}
            data=json.dumps(obj).encode();(root/'rules.json').write_bytes(data)
            r={'id':'spell/signal','file':'rules.json','pointer':'/spell/0','hash':digest(obj['spell'][0])}
            stamp=hashlib.sha256(data).hexdigest()
            verified=SourceReader(root).evidence(r,stamp,include_text=True)
            self.assertEqual(verified['text'],obj['spell'][0])
            self.assertEqual(verified['verification'],'exact-object')
            with self.assertRaises(ValueError):SourceReader(root).evidence({**r,'hash':'0'*64},stamp)
            (root/'rules.json').write_text('{"changed":true}')
            with self.assertRaises(ValueError):SourceReader(root).evidence(r,stamp)

    def test_public_mirror_allowed_but_private_targets_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for folder in ('5etools-homebrew','homebrews'):
                (root/folder).mkdir();(root/folder/'rules.json').write_text('{}')
            public=SourceReader(root)
            self.assertIsInstance(public.read_file('5etools-homebrew/rules.json')[1],dict)
            with self.assertRaises(ValueError):public.read_file('homebrews/rules.json')
            self.assertEqual(SourceReader(root,private=True).read_file('homebrews/rules.json')[1],{})
            try:(root/'linked.json').symlink_to(root/'homebrews/rules.json')
            except OSError:pass
            else:
                with self.assertRaises(ValueError):public.read_file('linked.json')
            with self.assertRaises(ValueError):public.read_file('../outside.json')

    def test_pointer_preserves_escaped_rule_keys(self):
        d={'a/b':{'~key':[{'name':'chosen'}]}}
        self.assertEqual(pointer(d,'/a~1b/~0key/0/name'),'chosen')
        with self.assertRaises(ValueError):pointer(d,'/a~1b/~0key/00')


if __name__=='__main__':unittest.main()
