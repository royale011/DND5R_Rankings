"""Release-independent tests for a source change going through the real target definitions."""
from pathlib import Path
import json
import tempfile
import csv
import sqlite3
import subprocess
import sys
import unittest
from unittest.mock import patch
from contextlib import closing

from dpr.resource_matrix import model
from strength.damage.rebuild import _filter_rows, _changes
from strength.damage.rebuild_delta import source_delta,target_delta


class DirectBuild(unittest.TestCase):
    def test_source_import_and_both_public_replay_orders(self):
        root=Path(__file__).resolve().parents[2]
        cases=(
            "import os,sys;os.environ['DND5R_SOURCE_ONLY_ROSTER']='1';os.environ.pop('DND5R_DPR_SHARED',None);"
            "from strength.damage.rebuild_inputs import seed;assert seed();"
            "assert not {'strength.damage.graph','strength.damage.replay','strength.damage.score','strength.damage.sampler'} & sys.modules.keys()",
            "import importlib;import strength.damage as package;from strength.damage import replay;"
            "assert replay is package.replay is importlib.import_module('strength.damage.replay').replay",
            "import importlib;child=importlib.import_module('strength.damage.replay');from strength.damage import replay;"
            "assert replay is child.replay",
        )
        for program in cases:
            with self.subTest(program=program):
                proc=subprocess.run([sys.executable,'-B','-X','utf8','-c',program],cwd=root,capture_output=True,text=True)
                self.assertEqual(proc.returncode,0,proc.stderr)

    def test_source_only_catalog_has_no_numerical_database_dependency(self):
        import os
        from strength.damage.rebuild_inputs import seed
        seed.cache_clear()
        with patch.dict(os.environ,{"DND5R_DPR_SHARED":"","DND5R_SOURCE_ONLY_ROSTER":"1"}):
            with patch("strength.release.hydrate",side_effect=AssertionError("a source-only catalog cannot read outcomes")):
                found=seed()
        self.assertTrue(any(x.name_en=="Fighter - Eldritch Knight" for x in found))
        self.assertFalse(any(x.name_en=="Fighter - Purple Dragon Knight (Banneret)" for x in found))

    def test_printed_gate_moving_level_uses_union_and_explicit_review(self):
        with tempfile.TemporaryDirectory() as d:
            rid="r1/subclassFeature/Test/LocalGuardian"
            paths=[]
            for label,level in (("before",3),("after",5)):
                p=Path(d)/label;p.mkdir();paths.append(p)
                with (p/"public-scope.csv").open("w",newline="",encoding="utf8") as f:
                    w=csv.writer(f);w.writerow(("identity","status","level_limit"));w.writerow(("Fighter/Test/Example","included","5"))
                db=sqlite3.connect(p/"resource-index.sqlite3")
                db.executescript("""CREATE TABLE career(identity,class_name,limit_level,object_id);
                 CREATE TABLE shelf(identity,variant,source,permission);CREATE TABLE feature_gate(identity,resource_id,level);
                 CREATE TABLE resource(id,name,kind,source,hash);""")
                db.execute("INSERT INTO career VALUES('Fighter/Test/Example','Fighter',5,'base')")
                db.execute("INSERT INTO shelf VALUES('Fighter/Test/Example','same','Test','full')")
                db.execute("INSERT INTO feature_gate VALUES('Fighter/Test/Example',?,?)",(rid,level))
                db.execute("INSERT INTO resource VALUES(?,'Source threshold','subclassFeature','Test',?)",(rid,label))
                db.commit();db.close()
            r=source_delta(*paths)
            self.assertFalse(r["automatic"]);self.assertEqual(r["review_required"],[rid])
            self.assertEqual(r["resources"][0]["possible_identity_shelf_level_ranges"],[["Fighter/Test/Example","same",3,5]])
            self.assertEqual(r["resources"][0]["possible_case_count"],3)
            # Same attack text, only the printed acquisition level moved.
            with closing(sqlite3.connect(paths[1]/"resource-index.sqlite3")) as db:
                db.execute("UPDATE resource SET hash='before'");db.commit()
            r=source_delta(*paths)
            self.assertTrue(r["automatic"]);self.assertEqual(r["review_required"],[])
            self.assertEqual(r["resources"][0]["classification"],"recompile_purchased_access")
            self.assertEqual(r["resources"][0]["possible_identity_shelf_level_ranges"],[["Fighter/Test/Example","same",3,4]])

    def test_caps_and_independent_lanes(self):
        rows=[("A","same","A",5,"public"),("A","related","A",5,"public"),("B","same","B",10,"public")]
        self.assertEqual([(r[0],r[1],r[2]) for r in _filter_rows(rows,["A","B"],[5,6],["ranged_burst"],["same"])],
                         [("A","same",5),("B","same",5),("B","same",6)])
        with self.assertRaises(KeyError):list(_filter_rows(rows,["unpublished"]))
        with self.assertRaises(ValueError):list(_filter_rows(rows,lanes=["invented"]))

    def test_default_target_and_timing_are_separate(self):
        book=model.read("bestiary/bestiary-xmm.json")
        compare=target_delta(book,book)
        self.assertEqual(compare["compared"],120);self.assertEqual(compare["physical_cells"],[])
        cr=model.targets()[1,"close_burst"]["cr"]
        mods=[]
        for mon in book["monster"]:
            typ=mon.get("cr");typ=typ.get("cr") if isinstance(typ,dict) else typ
            mods.append(dict(mon,hp=dict(mon["hp"],average=mon["hp"]["average"]+10)) if typ==cr and mon["source"]=="XMM" else mon)
        report=target_delta(book,dict(book,monster=mods))
        affected={(r["level"],r["lane"]) for r in report["physical_cells"]}
        self.assertEqual(affected,{key for key,result in model.targets().items() if result["cr"]==cr})
        self.assertTrue(all(set(row["changed"])=={"hp"} for row in report["physical_cells"]))
        with self.assertRaisesRegex(ValueError,"executable"):
            _changes({"scenes":[{"id":"arbitrary spell timing anywhere","op":"modify"}]})


if __name__=="__main__":unittest.main()
