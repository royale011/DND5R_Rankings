"""Prepare a transferred, verified frozen functional edition for numeric causal replays."""
from __future__ import annotations
from collections import defaultdict
from contextlib import closing
import csv
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import zlib
from .core import *


def restore(incoming,output):
    incoming=Path(incoming);output=Path(output);output.mkdir(parents=True,exist_ok=True)
    metadata=((incoming/"function-manifest.json") if (incoming/"function-manifest.json").is_file() else output/"function-manifest.json")
    rec=json.loads(metadata.read_bytes())
    for name,h in rec["files"].items():
        if Path(name).name!=name or not name.startswith("function") or not name.endswith(".sqlite3"):
            raise ValueError("unexpected input shard")
        p=incoming/name
        if p.is_file():
            if sha(p)!=h:raise ValueError(("transfer hash mismatch",p))
            destination=output/name
            if destination.is_file() and sha(destination)!=h:raise ValueError(("another functional edition already staged",destination))
            os.replace(p,destination)
        elif not (output/name).is_file() or sha(output/name)!=h:
            raise ValueError(("missing or changed initial shard",name))
    if metadata.parent==incoming:os.replace(metadata,output/metadata.name)
    return rec


def metadata(output):
    with closing(sqlite3.connect(output/"function.sqlite3",timeout=30)) as db:
        people=dict(db.execute("SELECT name,id FROM actor"))
        def evidence(f):
            value=db.execute("SELECT id FROM evidence WHERE path=?",(f.relative_to(ROOT).as_posix(),)).fetchone()
            if value:return value[0]
            cur=db.execute("INSERT INTO evidence(name,path,sha256,status) VALUES(?,?,?,?)",
                       (f.name,f.relative_to(ROOT).as_posix(),sha(f),"verified fixed source"));return cur.lastrowid
        for r in rows(PUB/"matched-books.csv"):
            db.execute("INSERT OR REPLACE INTO inheritance VALUES(?,?,?)",(r["受评身份与真实书架"],r["使用同书目的本职对照"],"same_book"))
        evidence(PUB/"matched-books.csv")
        protocol=NOTES/"base-class-trial/protocol.md";evidence(protocol)
        for ln in protocol.read_text("utf8").splitlines():
            terms=[v.strip() for v in ln.strip("|").split("|")] if ln.startswith("|") else []
            if len(terms)==5 and terms[0] in AXES:
                for j,prompt in enumerate(terms[1:]):
                    db.execute("UPDATE proposition SET prompt=? WHERE kind='controlled' AND idx=? AND branch=?",(prompt,AXES.index(terms[0]),j))
        db.execute("CREATE TABLE IF NOT EXISTS cap(actor INTEGER,tier INTEGER,env INTEGER,cap_start REAL,source INTEGER,PRIMARY KEY(actor,tier,env)) WITHOUT ROWID")
        if (output/"baseline.sqlite3").is_file():
            with closing(sqlite3.connect((output/"baseline.sqlite3").resolve().as_uri()+"?mode=ro",uri=True)) as prev:
                for key,t,env,start in prev.execute("SELECT k.key,w.tier,w.environment,w.cap_start FROM witness w JOIN subject k ON k.id=w.subject"):
                    db.execute("INSERT OR REPLACE INTO cap VALUES (?,?,?,?,?)",(people[key],t,int(env=="setting"),start,evidence(PREVIEW/"scores.csv")))
        from .rules import BANNERS,SCC
        old={"spell:silvery-barbs:scc":SCC,"item:banner-of-command:316":BANNERS["command"],"item:banner-of-life:316":BANNERS["life"],
             "item:dauntless-standard:316":BANNERS["dauntless"],"item:everlasting-banner:316":BANNERS["everlasting"]}
        for a,b in old.items():
            db.execute("UPDATE resource_rule SET id=? WHERE id=?",(b,a))
            db.execute("UPDATE dependency SET resource=? WHERE resource=?",(b,a))
        db.execute("INSERT OR REPLACE INTO source_state VALUES(?,?)",("default_input","signed physical comparisons before the 2.41.4 resource overlay"))
        db.commit()


def references(output,fixture):
    from .states import data
    sys.path.insert(0,str(PUB))
    from barbs_profiles import normalize_profile
    with closing(sqlite3.connect(output/"function.sqlite3")) as meta:
        names=dict(meta.execute("SELECT name,id FROM actor"))
        for lv in range(1,21):
            file=fixture/"fixed"/f"level-{lv}.json.gz";actual=data(file)
            sid=meta.execute("SELECT id FROM evidence WHERE path LIKE ?",(f"%/inputs-annotated/official/level-{lv}.json.gz",)).fetchone()[0]
            path=output/(f"function-l{lv:02}.sqlite3" if (output/f"function-l{lv:02}.sqlite3").is_file() else f"function-t{tier(lv)}.sqlite3")
            with closing(sqlite3.connect(path)) as db:
                memo={}
                def index(i):
                    if i not in memo:
                        raw=normalize_profile(actual["profiles"][i],"on")
                        h=hashlib.sha256(packed(raw).encode()).hexdigest()
                        row=db.execute("SELECT id FROM choice WHERE sig=?",(h,)).fetchone()
                        if row is None:raise ValueError(("fixed rear card absent",lv,i,h))
                        memo[i]=row[0]
                    return memo[i]
                db.execute("DELETE FROM selection WHERE cohort=0 AND actor=? AND lv=?",(names[FIXED],lv))
                for wi,stock in enumerate(actual["families"]["Bard"]):
                    for kit,draw in enumerate(stock):
                        groups=defaultdict(float)
                        for ids,w in draw:groups[tuple(index(i) for i in ids)]+=w
                        if abs(sum(groups.values())-1)>1e-10:raise ValueError(("fixed rear weights",lv,wi,kit))
                        for k,(ids,w) in enumerate(groups.items()):
                            db.execute("INSERT INTO selection VALUES (?,?,?,?,?,?,?,?,?)",(0,names[FIXED],lv,wi,kit,k,zlib.compress(packed(ids).encode(),3),w,sid))
                other=fixture/"shelves"/f"level-{lv}.json.gz"
                if other.is_file():
                    states=data(other)
                    for label in ("Ref","Bard","Bard@fixed"):
                        p=states.get(label)
                        if p:
                            db.execute("INSERT OR REPLACE INTO controlled VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                                (2,names[label],lv,0,*(zlib.compress(packed(p[k]).encode(),3) for k in ("panel","ward","alarm","civil","joint")),None,None,sid))
                db.commit()


def main():
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument("output",type=Path);ap.add_argument("--from-transfer",type=Path)
    ap.add_argument("--fixtures",type=Path);ap.add_argument("--partition",action="store_true")
    args=ap.parse_args()
    if args.from_transfer:restore(args.from_transfer,args.output)
    metadata(args.output)
    if args.fixtures:references(args.output,args.fixtures)
    if args.partition:
        from .partition import partition
        partition(args.output)
    from .build import verify
    info=verify(args.output);manifest={"schema":VERSION,"checks":info,"files":{p.name:sha(p) for p in sorted(args.output.glob("function*.sqlite3"))}}
    (args.output/"function-manifest.json").write_text(json.dumps(manifest,sort_keys=True,indent=2),encoding="utf8")
    print(info)


if __name__=="__main__":main()
