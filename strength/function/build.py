"""Build finite, source-stamped scenario and state shards from already measured observations."""
from __future__ import annotations

from collections import Counter,defaultdict
from contextlib import closing
import csv
import gzip
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import zlib

from .core import *

SCORE=TEMP/"parity/personal-score-preview"
ARCHIVE=TEMP/"parity/results"
DAY_SQL="INSERT INTO day VALUES ("+",".join("?" for _ in range(22))+")"
FIELD_SQL="INSERT INTO field VALUES ("+",".join("?" for _ in range(13))+")"
CTL_SQL="INSERT OR REPLACE INTO controlled VALUES ("+",".join("?" for _ in range(12))+")"
WIRE=("measured-days.csv.gz","measured-fields.csv.gz","measured-controlled.jsonl.gz")


def encode(value):
    return None if value is None else zlib.compress(packed(value).encode(),3)


def source_options():
    preview=json.loads((PREVIEW/"personal-score-run.json").read_bytes())
    for folder in (ARCHIVE,PUB):
        p=folder/"parity-observations-run.json"
        if p.is_file() and sha(p)==preview["encounters"]:
            source=json.loads(p.read_bytes())
            for prefix in ("","book-parent-"):
                for n in WIRE:
                    f=folder/(prefix+n)
                    if not f.is_file() or sha(f)!=source["outputs"].get(f.name):
                        raise ValueError(("signed complete source rows have changed",f))
            return folder,source,preview
    raise ValueError("the published preview's signed daily, field and control generation has not been restored")


class Writer:
    def __init__(self,root,source,preview):
        self.root=root;self.source=source;self.preview=preview
        self.meta=sqlite3.connect(root/"function.sqlite3")
        self.shards={t:sqlite3.connect(root/f"function-t{t}.sqlite3") for t in range(1,5)}
        for db,schema in [(self.meta,META_SCHEMA),*((d,SHARD_SCHEMA) for d in self.shards.values())]:
            db.execute("PRAGMA journal_mode=DELETE")
            db.execute("PRAGMA synchronous=OFF")
            db.execute("PRAGMA temp_store=MEMORY")
            db.executescript(schema)
        self.ids={};self.envs={};self.sources={};self.people={};self.official=set()
        self.cards=json.loads((NOTES/"tier-adventure-days/cards.json").read_bytes())["cards"]
        self.day_names={r["name"]:i for i,r in enumerate(self.cards)}
        self.field_names={f:i for i,f in enumerate(FIELDS)}
    def evidence(self,path,status="sealed",name=None):
        path=Path(path);name=name or path.as_posix()
        if name not in self.sources:
            i=len(self.sources)+1
            location=path.resolve().relative_to(ROOT).as_posix()
            self.meta.execute("INSERT INTO evidence VALUES (?,?,?,?,?)",(i,name,location,sha(path),status))
            self.sources[name]=i
        return self.sources[name]
    def env(self,name):
        name=name or "standard"
        if name not in self.envs:
            self.envs[name]=len(self.envs)
            self.meta.execute("INSERT INTO env VALUES (?,?)",(self.envs[name],name))
        return self.envs[name]
    def actor(self,name):
        if name not in self.ids:
            i=len(self.ids)+1;self.ids[name]=i
            cls,limit,public=self.people.get(name,(name.split("/")[0],20,0))
            self.meta.execute("INSERT INTO actor VALUES (?,?,?,?,?,?)",(i,name,cls,limit,int(name in self.official),public))
        return self.ids[name]
    def flush(self):
        self.meta.commit()
        for d in self.shards.values():d.commit()
    def close(self):
        for d in self.shards.values():d.close()
        self.meta.close()


def roster(w):
    names={r["身份"]:r for r in rows(PUB/"identities.csv")}
    cap={r["身份"]:int(r["出版等级上限"]) for r in rows(PREVIEW/"career-environments.csv")}
    preview={r["身份"]:r for r in rows(PREVIEW/"scores.csv")}
    w.official={r["身份"] for r in rows(PREVIEW/"official-functional.csv")}
    for key,r in preview.items():
        parent=key.removesuffix(LINKED)
        cls=names.get(parent,{}).get("本职",r["本职"])
        w.people[key]=(cls,cap[key],1)
    for key,r in names.items():w.people.setdefault(key,(r["本职"],int(r["截止级"]),0))
    w.people.update({REF:("Ref",20,0),FIXED:("Bard",20,0)})
    for c in CORE:w.people[c+PAID]=(c,20,0)
    for key in sorted(w.people):w.actor(key)
    w.env("standard")
    for r in rows(PUB/"setting-shares.csv.gz"):
        key=r["人物"];i=w.actor(key);lv=int(r["等级"]);env=w.env(r["环境"]);p=float(r["场景内采用率"])
        w.meta.execute("INSERT OR REPLACE INTO region VALUES (?,?,?,?)",(i,lv,env,p))
        linked=key+LINKED
        if linked in w.people:w.meta.execute("INSERT OR REPLACE INTO region VALUES (?,?,?,?)",(w.actor(linked),lv,env,p))
    for i,card in enumerate(w.cards):
        w.meta.execute("INSERT INTO scenario VALUES (?,?,?,?,?,?,?,?,?)",
                       (i,card["tier"],card["name"],card["clock"],card["briefing"],card["combat_points"]/100,
                        packed(card["sequence"]),packed(card.get("tags",[])),packed(card["rest"])))
    install_preferences(w.meta)
    for path in (PREVIEW/"personal-score-run.json",PUB/"identities.csv",PREVIEW/"career-environments.csv",NOTES/"tier-adventure-days/cards.json"):
        w.evidence(path)

def install_preferences(meta):
    for i,axis in enumerate(AXES):
        for j,p in enumerate(CASE_W):meta.execute("INSERT INTO preference VALUES (?,?,?,?,?)",
            (f"control.{i}.{j}","control",AXIS_GROUP[i],p*AXIS_W[i]/2,"seat_pp"))
    for i,(g,p) in enumerate(zip(FIELD_GROUP,FIELD_W,strict=True)):
        for j in range(2):meta.execute("INSERT INTO preference VALUES (?,?,?,?,?)",(f"field.{i}.{j}","field",g,p/2,"seat_pp"))
    for i in range(20):meta.execute("INSERT INTO preference VALUES (?,?,?,?,?)",(f"day.{i}","days","五日",.1,"seat_pp"))
    for idx in range(8):meta.execute("INSERT INTO preference VALUES (?,?,?,?,?)",(f"ward.{idx}","control","五轮守闸",.02/8,"seat_pp"))
    for j,weight in enumerate((.01,.005,.005)):
        for wide in range(2):
            for mode,share in ((0,.75),(2,.25)):
                ix=j*8+wide*4+mode
                meta.execute("INSERT INTO preference VALUES (?,?,?,?,?)",(f"alarm.{ix}","control","先攻与豁免",weight*share/2,"seat_pp"))
    for j in range(6):meta.execute("INSERT INTO preference VALUES (?,?,?,?,?)",(f"civil.{j}","control","交涉" if j<2 else "战役",.005/(2 if j<2 else 4),"seat_pp"))


def archives(w):
    for cohort,prefix in ((1,""),(2,"book-parent-")):
        fp=w.source/(prefix+WIRE[0]);source=w.evidence(fp)
        for r in rows(fp):
            lv=int(r["等级"]);di=w.day_names[r["日程"]];seed=int(r["确认种子"]);rep=(870251,431887).index(seed)
            a=w.actor(r["身份"]);env=w.env(r["环境"]);team={"混合":0,"诗人":1}[r["队伍"]]
            value=[float(r[n]) for n in ("整日完成比例","战斗段交付","非战段交付","首岗完成","次岗完成","同时完成")]
            w.shards[tier(lv)].execute(DAY_SQL,(cohort,a,lv,env,di,team,rep,0,int(r["预选策略"]),seed,int(r["样本数"]),*value,float(r["同队净增pp"]),float(r["配对标准误pp"]),float(r["休息次数"]),float(r["消耗次数"]),source))
        fp=w.source/(prefix+WIRE[1]);source=w.evidence(fp)
        for r in rows(fp):
            lv=int(r["等级"])
            w.shards[tier(lv)].execute(FIELD_SQL,(cohort,w.actor(r["身份"]),lv,w.env(r["环境"]),w.field_names[r["岗位"]],int(r["现场"]),int(r["主动作与专注已占用"]),0,int(r["预选策略"]),float(r["甲批达成率"]),float(r["乙批达成率"]),int(r["每批样本"]),source))
        fp=w.source/(prefix+WIRE[2]);source=w.evidence(fp)
        with gzip.open(fp,"rt",encoding="utf8") as reader:
            for line in reader:
                k,lv,p=json.loads(line)
                bits=[encode(p.get(n)) for n in ("panel","ward","alarm","civil","joint")]
                w.shards[tier(lv)].execute(CTL_SQL,(cohort,w.actor(k),lv,0,*bits,None,None,source))
        w.flush()


def reference_terms(w):
    path=PREVIEW/"score-level-net.csv.gz";source=w.evidence(path)
    for line in rows(path):
        lv=int(line["等级"]);a=w.actor(line["身份"]);env=int(line["环境"]=="设定加权")
        for j,team in enumerate(("混合","诗人")):
            w.shards[tier(lv)].executemany("INSERT INTO reference_term VALUES (?,?,?,?,?,?,?)",
                [(a,lv,env,j,g,float(line[g+team+"pp"]),source) for g in MODULES])
    paths=((1,SCORE/"gate-evidence.csv.gz"),(0,SCORE/"official-parity-gates.csv.gz"))
    for cohort,path in paths:
        source=w.evidence(path)
        for line in rows(path):
            lv=int(line["等级"]);a=w.actor(line["身份"])
            if cohort:
                values=[line[n] for n in ("见证","现场直接pp","复现pp","门槛pp","辅证pp","同日前提","通过")]
            else:
                values=[line[n] for n in ("资格","新场合直接见证pp","异场佐证pp","直接门槛pp","佐证门槛pp","同日条件成立","通过")]
            def flag(v):
                if str(v) in ("False","0","0.0"):return 0
                if str(v) in ("True","1","1.0"):return 1
                raise ValueError(("unknown gate value",v))
            w.shards[tier(lv)].execute("INSERT OR REPLACE INTO gate VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (cohort,a,lv,w.env(line.get("环境","standard")),values[0],*(float(x) for x in values[1:5]),flag(values[5]),flag(values[6]),source))


def build(output_dir,*,source_root=None):
    output_dir=Path(output_dir).resolve();output_dir.mkdir(parents=True,exist_ok=True)
    source,obs,preview=source_options()
    with tempfile.TemporaryDirectory(dir=output_dir,prefix=".function-build-") as folder:
        folder=Path(folder)
        w=Writer(folder,source,preview)
        try:
            roster(w)
            from .official import officials
            officials(w)
            archives(w);reference_terms(w)
            from .conditional import conditional
            conditional(w)
            from .states import states
            states(w)
            w.flush()
        finally:w.close()
        from .partition import partition
        partition(folder)
        result=verify(folder)
        for p in sorted(folder.glob("function*.sqlite3")):os.replace(p,output_dir/p.name)
        manifest={"schema":VERSION,"signed_encounters":preview["encounters"],"files":{p.name:sha(p) for p in sorted(output_dir.glob("function*.sqlite3"))},
                  "checks":result}
        out=output_dir/"function-manifest.json"
        out.write_text(json.dumps(manifest,sort_keys=True,ensure_ascii=False,indent=2),encoding="utf8")
        return manifest


def verify(output_dir):
    from .store import FunctionStore
    report={}
    with FunctionStore(output_dir) as store:
        for db in (store.meta,*store.shards.values()):
            if db.execute("PRAGMA quick_check").fetchone()[0]!="ok":raise ValueError("invalid function database")
        report["public_actors"]=store.meta.execute("SELECT count(*) FROM actor WHERE public=1").fetchone()[0]
        for table in ("day","field","controlled","gate","selection"):
            report[table]=sum(d.execute(f"SELECT count(*) FROM {table}").fetchone()[0] for d in store.shards.values())
        if report["public_actors"]!=622 or not all(report[k] for k in ("day","field","controlled","gate","selection")):
            raise ValueError(("incomplete default measurement coverage",report))
    return report
