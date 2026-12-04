"""Backfill one actual subclass at a time into the existing class/level's numeric cache."""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
import json
import os
import sqlite3
import sys
import subprocess
import time
from tempfile import NamedTemporaryFile
from pathlib import Path

from official_damage import CACHE,ROOT,DEFAULT_ARCHIVE,OPTIONAL_RULES_DICE,archive_inputs,bounded_dice,setup
from official_damage_atomic import replace,writer_lock
sys.path.insert(0,str(ROOT))
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import LANES
from dpr.resource_matrix.subclasses import measure
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.deployment import preparation


def remeasure(task):
    cls,lv,name,meta=task
    rules,dice,numeric,_=setup()
    if (rules,dice)!=(meta["rules"],meta["dice"]):raise ValueError("子职分片和正式规则不一致")
    folder=CACHE/meta["folders"][cls];folder.mkdir(exist_ok=True)
    if (folder/f"{cls}-{lv}-all.json").is_file():return cls,lv,name,0
    database=folder/f"{cls}-{lv}-lanes.sqlite3";seeded=folder/f"{cls}-{lv}-verified-seed.json"
    if not seeded.is_file():
        with writer_lock(folder/f"{cls}-{lv}-seed.lock"):
            snapshot,source=archive_inputs(DEFAULT_ARCHIVE,cls,lv)
            if snapshot and not seeded.exists():
                statement=subprocess.run([sys.executable,"-B","-X","utf8",str(Path(__file__).with_name("official_damage.py")),
                    "--seed-lanes",str(snapshot),str(source),cls,str(lv),str(database)],
                    check=True,capture_output=True,encoding="utf8")
                with NamedTemporaryFile(dir=folder,mode="w",encoding="utf8",delete=False) as fp:
                    fp.write(statement.stdout.strip());tmp=Path(fp.name)
                replace(tmp,seeded)
    spec=next(s for s in catalog() if s.cls==cls and s.name==name)
    bounded_dice(cls);start={l:engine.native(cls,lv,l) for l in LANES}
    db=sqlite3.connect(database,timeout=120)
    db.execute("CREATE TABLE IF NOT EXISTS result(key TEXT PRIMARY KEY,value TEXT NOT NULL) WITHOUT ROWID")
    sampler=measure.JobCache(numeric/f"{cls}-{lv}.sqlite3",
             [CACHE/("dice-"+d)/f"{cls}-{lv}.sqlite3" for d in OPTIONAL_RULES_DICE if d!=dice])
    target=CACHE/("shards-"+rules+"-"+dice);target.mkdir(exist_ok=True)
    status=target/f"worker-{os.getpid()}.json";began=time.time();made=0
    options=list(reversed(measure.options(cls,lv,spec)))
    try:
        for index,opt in enumerate(options):
            if (folder/f"{cls}-{lv}-all.json").is_file():break
            ports=measure.make_portfolios(cls,lv,spec,opt,start);scopes=preparation(cls,lv,spec,opt)
            keys={l:repr(k) for l,k in measure.lane_keys(ports,scopes).items()}
            needed=[l for l,k in keys.items() if db.execute("SELECT 1 FROM result WHERE key=?",(k,)).fetchone() is None]
            if needed:
                _,_,data=engine.solve_class_level(cls,lv,256,8192,engine.SEED,portfolios=ports,simulation=sampler,
                                                  lanes=needed,party=True,deployments=scopes)
                with db:
                    for l,v in data.items():
                        k=keys[l];previous=db.execute("SELECT value FROM result WHERE key=?",(k,)).fetchone()
                        if previous and json.loads(previous[0])!=v:raise ValueError((name,lv,opt,l,"并行工位出现不同结果"))
                        db.execute("INSERT OR IGNORE INTO result VALUES (?,?)",(k,json.dumps(v,ensure_ascii=False,separators=(",",":"))))
                        made+=int(previous is None)
            with NamedTemporaryFile(dir=target,mode="w",encoding="utf8",delete=False) as mark:
                json.dump(dict(cls=cls,level=lv,subject=spec.key,finished_cards=index+1,cards=len(options),
                               added_unique_lanes=made,started=began,updated=time.time()),mark);tmp=Path(mark.name)
            replace(tmp,status)
    finally:db.close();sampler.close()
    return cls,lv,name,made


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("--class-name",default="Paladin");cli.add_argument("--levels",type=int,nargs="+",required=True)
    cli.add_argument("--subjects",nargs="+",required=True);cli.add_argument("--workers",type=int,default=1)
    args=cli.parse_args();meta=json.loads((CACHE/"active-run.json").read_text("utf8"))
    tasks=[(args.class_name,lv,subject,meta) for lv in args.levels for subject in args.subjects]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for f in as_completed([pool.submit(remeasure,t) for t in tasks]):print("独立子职分片",*f.result(),flush=True)

if __name__=="__main__":main()
