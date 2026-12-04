from pathlib import Path
from contextlib import contextmanager
import shutil
import sqlite3
import tempfile
import unittest

from strength import source_update
from strength.resources import schema
from strength.storage import checksum,write_json


@contextmanager
def writable(path):
    db=sqlite3.connect(path)
    try:
        with db:yield db
    finally:db.close()


class UpdateTests(unittest.TestCase):
    def _index(self,root):
        root.mkdir()
        with writable(root/'resource-index.sqlite3') as db:
            db.executescript(schema.SCHEMA)
            db.execute("INSERT INTO publication VALUES('book','official','Rules',1)")
            db.execute("INSERT INTO input_file VALUES('r.json','original',NULL,'core')")
            for rid in ('spell','feature'):
                db.execute("INSERT INTO resource VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                           (rid,'spell','book',rid,'','rule','actor','action','','old-'+rid,'r.json','/s',None,'[]'))
            db.execute("INSERT INTO dependency VALUES('feature','spell','grants','/grant')")
        return root

    def test_source_fingerprint_does_not_silently_apply_new_mechanics(self):
        with tempfile.TemporaryDirectory() as tmp:
            a=self._index(Path(tmp)/'a');b=Path(tmp)/'b';shutil.copytree(a,b)
            self.assertEqual(source_update.compare(a,b)['resources'],{})
            with writable(b/'resource-index.sqlite3') as db:
                db.execute("UPDATE resource SET hash='new-spell' WHERE id='spell'")
                db.execute("UPDATE input_file SET sha256='changed'")
            d=source_update.compare(a,b)
            self.assertEqual((d['dependent_resources'],d['changed_inputs']),(['feature'],['r.json']))
            self.assertEqual(source_update.bind(d)['needs_rule_interpretation'],['spell'])
            same={'spell':{'before':'old-spell','after':'new-spell','equivalent':'Only the translated display name changed.'}}
            self.assertTrue(source_update.bind(d,same)['ready'])
            same['spell']['after']='wrong'
            with self.assertRaises(ValueError):source_update.bind(d,same)
            with writable(b/'resource-index.sqlite3') as db:db.execute("DELETE FROM resource WHERE id='spell'")
            bnd=source_update.bind(source_update.compare(a,b))
            self.assertEqual(bnd['scenario']['resources'],[{'op':'ban','id':'spell'}])

    def test_changed_resource_coordinates_are_detected_with_same_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            a=self._index(Path(tmp)/'a');b=Path(tmp)/'b';shutil.copytree(a,b)
            name='resource-rules-spell.sqlite3'
            for p,n in ((a,5),(b,10)):
                with writable(p/name) as db:
                    db.executescript(schema.RULE_SCHEMA)
                    db.execute('INSERT INTO coordinate VALUES(?,?,?,?,?,?,?,?,?,?)',('spell','range','rule','actor',n,1,str(n),'feet','/range','printed'))
                write_json(p/'resource-manifest.json',{'files':{name:checksum(p/name)}})
            d=source_update.compare(a,b)
            self.assertEqual(d['resources']['spell']['reasons'],['coordinate'])
            self.assertEqual(d['dependent_resources'],['feature'])
