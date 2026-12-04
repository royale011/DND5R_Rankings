"""Read the published fixed-card numbers, including retained actions, EGW and Sorrow, without a multi-GB class archive."""
from functools import cache,lru_cache
import csv
import gzip
import hashlib
import json
from pathlib import Path
import sqlite3
from tempfile import NamedTemporaryFile
from official_damage_barbs_inputs import HERE,SCRATCH
from official_damage_barbs_parent import asset
from official_damage_atomic import replace
from dpr.resource_matrix.model import CN

@cache
def database():
    name="dpr-measured-profiles.csv.gz"
    expected=json.loads(asset("dpr-run.json").read_text("utf8"))["sha256"][name]
    return SCRATCH/("source-profiles-"+expected[:20]+".sqlite3"),expected

def build():
    target,expected=database()
    if target.is_file():return
    source=asset("dpr-measured-profiles.csv.gz")
    with source.open("rb") as f:assert hashlib.file_digest(f,"sha256").hexdigest()==expected
    target.parent.mkdir(exist_ok=True,parents=True)
    with NamedTemporaryFile(dir=target.parent,delete=False) as tmp:p=Path(tmp.name)
    db=sqlite3.connect(p)
    try:
        db.execute("CREATE TABLE profile(c TEXT,lv INTEGER,who TEXT,opt TEXT,lane TEXT,n REAL,o REAL,np REAL,op REAL,PRIMARY KEY(c,lv,who,opt,lane)) WITHOUT ROWID")
        db.execute("PRAGMA synchronous=OFF")
        names={value:key for key,value in CN.items()}
        with gzip.open(source,"rt",encoding="utf-8-sig",newline="") as f:
            entries=((r["测算底盘"],int(r["等级"]),r["身份"],r["固定选择代码"],names[r["分项"]],float(r["N可归因%"]),float(r["own可归因%"]),
                      float(r["N有效%"]),float(r["own有效%"])) for r in csv.DictReader(f))
            db.executemany("INSERT INTO profile VALUES (?,?,?,?,?,?,?,?,?)",entries)
        db.commit()
    finally:db.close()
    replace(p,target)

@lru_cache(maxsize=3)
def class_level(cls,lv):
    path,_=database()
    if not path.is_file():build()
    db=sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)
    try:
        result={}
        for k,o,l,n,s,np,sp in db.execute("SELECT who,opt,lane,n,o,np,op FROM profile WHERE c=? AND lv=?",(cls,lv)):
            result.setdefault(k,{}).setdefault(o,{})[l]={"N":{"attributed":n,"pct":np},"own":{"attributed":s,"pct":sp}}
        return result
    finally:db.close()
if __name__=="__main__":build();print(database()[0],flush=True)
