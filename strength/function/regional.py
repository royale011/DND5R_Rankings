"""The exact paid thirteen-class opposition and local task set used to witness the upper bands."""
import argparse
from contextlib import closing
from functools import lru_cache
import gzip
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import zipfile
from .core import *
from .store import ReplayRequired
from strength.storage import atomic_bytes

FILE="function-regional-peers.sqlite3"
PAID_KEY="@paid-drops"
WHO=(*CORE,REF,FIXED)


def publish(stage,scope):
    stage,scope=Path(stage),Path(scope);src=scope/"engine";rules=json.loads((scope/"engine.json").read_bytes())
    manifest=json.loads((PUB/"parity-peer-run.json").read_bytes());archive=PUB/"parity-peer-endpoints.zip"
    if sha(archive)!=manifest["sha256"]:raise ValueError("original regional qualification attestations changed")
    with tempfile.NamedTemporaryFile(dir=stage,prefix=".function-region-",delete=False) as f:temp=Path(f.name)
    try:
        with closing(sqlite3.connect(temp)) as db,zipfile.ZipFile(archive) as publication:
            db.executescript("""CREATE TABLE asset(name TEXT PRIMARY KEY,sha256 TEXT,data BLOB) WITHOUT ROWID;
                CREATE TABLE roster(level INTEGER,env TEXT,plan TEXT,original BLOB,source BLOB,original_sha TEXT,source_sha TEXT,
                                     PRIMARY KEY(level,env)) WITHOUT ROWID;""")
            def put(name,blob,h=None):
                actual=hashlib.sha256(blob).hexdigest()
                if h and h!=actual:raise ValueError(("regional source changed",name))
                db.execute("INSERT INTO asset VALUES(?,?,?)",(name,actual,gzip.compress(blob,compresslevel=5,mtime=0)))
            for k,val in rules.items():put("engine/"+k,(src/k).read_bytes(),val)
            put("engine.json",(scope/"engine.json").read_bytes())
            signed_cards={}
            for r in json.loads((scope/"sources.json").read_bytes()):
                loc=r["实际路径"].replace("\\","/")
                kind="fixed-native" if "/confirmation/" in loc else "actors"
                if r.get("actorsSHA256"):signed_cards.setdefault((kind,int(r["等级"])),set()).add(r["actorsSHA256"])
            for name in ("actors","fixed-native"):
                for path in sorted((scope/name).glob("*.json.gz")):
                    if path.name.startswith("level-"):
                        lv=int(path.name.split("-")[1].split(".")[0]);expected=signed_cards.get((name,lv),set())
                        if len(expected)!=1:raise ValueError(("conflicting original regional card signatures",name,lv,expected))
                        put(f"{name}/{path.name}",path.read_bytes(),next(iter(expected)))
                    elif path.name=="world.json.gz":put(f"{name}/{path.name}",path.read_bytes())
            for coord,plan in json.loads((scope/"plan.json").read_bytes()).items():
                lv,env=coord.split("/",1);lv=int(lv);n=f"level-{lv}.json.gz"
                source="source/"+env+"/"+n;file="local/"+env+"/"+n
                xx=publication.read(file);yy=publication.read(source)
                for tag,val in ((file,xx),(source,yy)):
                    if hashlib.sha256(val).hexdigest()!=manifest["files"][tag]:raise ValueError(("regional endpoint checksum",tag))
                db.execute("INSERT INTO roster VALUES(?,?,?,?,?,?,?)",(lv,env,packed(plan),xx,yy,manifest["files"][file],manifest["files"][source]))
            db.commit()
            if db.execute("SELECT COUNT(*) FROM roster").fetchone()[0]!=166:raise ValueError("missing matched regional party")
        os.replace(temp,stage/FILE)
    finally:temp.unlink(missing_ok=True)


def _bank(stage):
    file=Path(stage)/FILE
    if not file.is_file():raise ReplayRequired({"missing":FILE})
    return sqlite3.connect(file.resolve().as_uri()+"?mode=ro",uri=True)


def read_result(p):
    return json.loads(gzip.decompress(p.read_bytes()))


def _roll_folder(db):
    hh=db.execute("SELECT sha256 FROM asset WHERE name='engine.json'").fetchone()[0]
    parent=ROOT/"tmp/strength-vectors/function-regional"/hh
    mark=parent/"ready.json"
    if not mark.is_file():
        parent.parent.mkdir(parents=True,exist_ok=True)
        # Multiple callers see complete bytes or an identical racing winner.
        with tempfile.TemporaryDirectory(dir=parent.parent) as td:
            work=Path(td)/"payload";work.mkdir()
            for name,h,encoded in db.execute("SELECT * FROM asset"):
                data=gzip.decompress(encoded)
                if hashlib.sha256(data).hexdigest()!=h:raise ValueError(("regional preparation not intact",name))
                target=(work/name).resolve()
                if not target.is_relative_to(work.resolve()):raise ValueError("invalid regional member")
                target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
            (work/"ready.json").write_text(packed({"physics":hh}),encoding="utf8")
            try:os.rename(work,parent)
            except OSError:
                if not mark.is_file():raise
    return parent


def _arm(parent,lv,scene,plan,mode):
    from .replay import _compute_allowed
    _compute_allowed()
    results={}
    for kind,keys in (("actors",set(plan["native"])|set(plan["paid"])),
                      ("fixed-native",(set(CORE)-set(plan["native"]))|{REF,"Bard"})):
        data=parent/kind;f=f"level-{lv}.json.gz";files0=json.loads(gzip.decompress((data/f).read_bytes()))["families"]
        if not keys<=set(files0):raise ValueError(("missing fixed native",kind,lv,keys-set(files0)))
        with tempfile.TemporaryDirectory(dir=parent.parent) as td:
            command_root=Path(td)
            for tag in ("day0","day1","field0"):
                day=tag.startswith("day");rep=int(tag[-1]);output=command_root/tag;output.mkdir()
                params=[f"levels={lv}","n=512","screen=48","seed="+str((870251,431887)[rep] if day else 1512201),"setting="+scene]
                if day:params+=["days="+",".join(map(str,plan["days"])),"train="+str((290117,913991)[rep])]
                params+=["keys="+"|".join(sorted(keys)),("run=" if day else "folder=")+os.path.relpath(output,data)]
                app=parent/"engine/tier-adventure-days"/("trial" if day else "field-trial")/"roll.mjs"
                proc=subprocess.run(["node",str(app),*params],capture_output=True,env={**os.environ,"DND5R_TRIAL_CACHE":str(data),"DND5R_BARBS":mode})
                if proc.returncode:raise ValueError(("actual regional SCC confirmation",kind,lv,scene,mode,tag,proc.stderr.decode(errors="replace")[-1300:]))
                item=read_result(output/f);rows_=item.get("rows",[]) if day else item["data"]
                if day:
                    if not rows_ or not isinstance(rows_[0],dict):raise ValueError(("unknown regional day schema",tag,rows_[:1]))
                    block={(r["key"],r["day"],r["shell"]):r["means"][0] for r in rows_}
                else:block={(k,i,b,int(h)):(v,w) for k,_,i,b,h,p,v,w in rows_}
                results[kind,tag]=block
    def val(tag,k,*coord):
        key=(k,*coord)
        return results["actors",tag][key] if key in results["actors",tag] else results["fixed-native",tag][key]
    return val


@lru_cache(300)
def endpoints(stage,lv,scene,mode):
    with closing(_bank(stage)) as bank:
        row=bank.execute("SELECT plan,original,source,original_sha,source_sha FROM roster WHERE level=? AND env=?",(lv,scene)).fetchone()
        if not row:raise ReplayRequired({"region":scene,"level":lv,"missing":"no such published local opponent card"})
        plan=json.loads(row[0]);original=json.loads(gzip.decompress(row[1]));sources=json.loads(gzip.decompress(row[2]))
        if mode in (0,2):data=original
        elif mode==1:
            revision=hashlib.sha256(packed([row[3],row[4],bank.execute("SELECT sha256 FROM asset WHERE name='engine.json'").fetchone()[0],mode]).encode()).hexdigest()
            cache=ROOT/"tmp/strength-vectors/function-regional-output"/(revision+".json.gz")
            if cache.is_file():data=read_result(cache)
            else:
                root=_roll_folder(bank);data={"day":[],"field":[]}
                for state in ("on","off"):
                    val=_arm(root,lv,scene,plan,state)
                    for tag,k,i,b,h,share,n0,n1,p0,p1,old_r0,old_r1 in sources:
                        real="Bard" if k==FIXED else k;paid=real+PAID_KEY
                        if tag=="day":
                            base=[val("day"+str(j),real,i,b) for j in (0,1)]
                            high=[val("day"+str(j),paid,i,b) for j in (0,1)] if share else base
                            ref=[val("day"+str(j),REF,i,b) for j in (0,1)]
                            if state=="off":data["day"].append([k,i,b,50*sum((1-share)*x+share*y-r for x,y,r in zip(base,high,ref,strict=True))])
                        else:
                            base=val("field0",real,i,b,h);high=val("field0",paid,i,b,h) if share else base
                            ref=val("field0",REF,i,b,h)
                            if state=="off":data["field"].append([k,i,b,h,[(1-share)*x+share*y for x,y in zip(base,high,strict=True)]])
                        if state=="on":
                            given=[n0,n1,p0,p1,old_r0,old_r1]
                            if max(abs(z-w) for z,w in zip(given,[*base,*high,*ref],strict=True))>2e-9:
                                raise ValueError(("regional original physicals not reproduced",lv,scene,k,tag,i,b,h,given,[*base,*high,*ref]))
                cache.parent.mkdir(parents=True,exist_ok=True);atomic_bytes(cache,gzip.compress(packed(data).encode(),mtime=0))
        else:raise ReplayRequired({"region":scene,"missing":"regional opposition under this combined intervention"})
    days={(k,i,team):v for k,i,team,v in data["day"]}
    fields={(k,i,b,h):tuple(v) for k,i,b,h,v in data["field"]}
    return days,fields


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("stage",type=Path);p.add_argument("source",type=Path)
    p.add_argument("--check",nargs=2,metavar=("LEVEL","ENV"));a=p.parse_args()
    if not (a.stage/FILE).is_file():publish(a.stage,a.source)
    if a.check:
        from strength.storage import write_json
        lv,env=int(a.check[0]),a.check[1];on=endpoints(a.stage,lv,env,0);off=endpoints(a.stage,lv,env,1)
        changed_day=[[*k,v,off[0][k]] for k,v in on[0].items() if abs(v-off[0][k])>1e-10]
        changed_role=[[*k,v,off[1][k]] for k,v in on[1].items() if max(abs(x-y) for x,y in zip(v,off[1][k],strict=True))>1e-10]
        write_json(a.stage/f"function-regional-scc-{env}-{lv}.json",{"level":lv,"region":env,"regimes":["on","off"],"peers":WHO,
                   "real_opposed_day_margins":len(on[0]),"funded_role_pairs":len(on[1]),"changed_days":changed_day,"changed_roles":changed_role})
        print(lv,env,len(on[0]),len(on[1]),len(changed_day),len(changed_role))
