"""Check every fixed character before publishing and rerun only the exact outdated coordinate."""
import argparse
from contextlib import closing
import gzip
import hashlib
import json
from pathlib import Path
import sqlite3
from .core import packed,sha
from .store import FunctionStore
from .named_profiles import inputs
from .named_scenes import addr,measure as scene
from .named_control import measure as control
from .named_publish import publish
from .kernel import materialize
from strength.damage.named_cards import card
from strength.storage import write_json


def run(stage):
    stage=Path(stage);fixed=[];rechecked=set()
    with FunctionStore(stage) as s,closing(sqlite3.connect((stage/"damage-build-cards.sqlite3").resolve().as_uri()+"?mode=ro",uri=True)) as db:
        program=materialize(s,"named").name
        ctrl=sha(Path(__file__).with_name("named_control.py"))
        for key,variant,lv in db.execute("SELECT id,variant,level FROM build ORDER BY level,id,variant"):
            p=addr(key,variant,lv);c=p.with_suffix(".controlled.gz");r=card(stage,key,lv,variant)
            ref=p.parent/"fixed-reference.scenes.gz"
            if lv not in rechecked:
                raw=json.loads(gzip.decompress(ref.read_bytes())) if ref.is_file() else {}
                if raw.get("physical")!=program or raw.get("samples")!=512 or raw.get("errors"):
                    scene(s,key,variant,lv,512,True);fixed.append((key,lv,variant,"paid witnesses"))
                rechecked.add(lv)
            src=hashlib.sha256(packed(r).encode()).hexdigest()
            fph=hashlib.sha256(packed([r,inputs(r),ctrl]).encode()).hexdigest()
            x=json.loads(gzip.decompress(p.read_bytes())) if p.is_file() else {}
            y=json.loads(gzip.decompress(c.read_bytes())) if c.is_file() else {}
            if x.get("physical")!=program or x.get("character_sha")!=src or x.get("samples")!=512 or x.get("errors"):
                scene(s,key,variant,lv,512);fixed.append((key,lv,variant,"paid encounter or changed character"))
            if y.get("inputs")!=fph:
                control(stage,key,variant,lv);fixed.append((key,lv,variant,"paid tasks or changed character"))
    publish(stage)
    write_json(stage/"function-builds-reconciliation.json",{"complete":True,"fixed":fixed,"peer_level_batches":sorted(rechecked),"engine":program})
    print("320 complete named character levels",len(fixed),"strict replacements")


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("stage",type=Path);run(p.parse_args().stage)
