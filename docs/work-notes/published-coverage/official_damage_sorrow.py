"""Final source-specific replay for Sorrow Knight with the same class and target."""
import argparse
import hashlib
import json
import sqlite3
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
from official_damage import CACHE,ROOT,OPTIONAL_RULES_DICE,bounded_dice,setup
from official_damage_export import publish
from dpr.resource_matrix.engine import SEED
from dpr.resource_matrix.subclasses.measure import compute
ID="Fighter/Sorrow Knight/DnDBeyondDrops"

def directory():
    h=hashlib.sha256()
    for name in ("dpr/resource_matrix/subclasses/martial_fighter.py","dpr/resource_matrix/drops.py",
                 "dpr/cleave.py","dpr/area_conditions.py","dpr/drop_pacts.py","dpr/resource_matrix/subclasses/adoption.py"):
        h.update((ROOT/name).read_bytes())
    return CACHE/("sorrow-final-"+h.hexdigest()[:16])

def replay(lv,target):
    common,dice,numeric,by=setup()
    bounded_dice("Fighter")
    if target!=directory():raise RuntimeError("来源文件在哀恸骑士批次中改变，需要重新生成候选。")
    target.mkdir(exist_ok=True)
    name=f"Fighter-{lv}-lanes.sqlite3"
    if (target/f"Fighter-{lv}-filtered.json").is_file():return lv
    db=sqlite3.connect((target/name).as_uri(),uri=True,timeout=120)
    try:
        db.execute("CREATE TABLE IF NOT EXISTS result (key TEXT PRIMARY KEY,value TEXT NOT NULL) WITHOUT ROWID")
        recorded=[p for version in OPTIONAL_RULES_DICE for loc in ("","sorrow-only/")
                  for p in CACHE.glob("results-*-"+version+"-*/"+loc+name)]
        for f in [*recorded,*CACHE.glob("sorrow-final-*/"+name)]:
            if f.parent==target:continue
            db.execute("ATTACH DATABASE ? AS old",(f.as_uri()+"?mode=ro",))
            db.execute("INSERT OR IGNORE INTO result SELECT key,value FROM old.result")
            db.commit();db.execute("DETACH DATABASE old")
    finally:db.close()
    previous=[CACHE/("dice-"+v)/f"Fighter-{lv}.sqlite3" for v in OPTIONAL_RULES_DICE
              if v!=dice]
    compute(("Fighter",lv,256,8192,SEED,target,numeric,("Sorrow Knight",),None,previous))
    return lv

def main():
    import os
    cli=argparse.ArgumentParser();cli.add_argument("--workers",type=int,default=2);args=cli.parse_args()
    p=directory();p.mkdir(exist_ok=True)
    (p/"run.json").write_text(json.dumps({"pid":os.getpid(),"parent_pid":os.getppid(),"workers":args.workers}),encoding="utf8")
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        jobs=[pool.submit(replay,i,p) for i in (1,2,3,4,20,17,18,19,5,6,7,8,9,10,11,12,13,14,15,16)]
        closed=set()
        for f in as_completed(jobs):
            print("哀恸骑士",f.result(),flush=True)
            phases=((1,4),(5,10),(11,16),(17,20))
            ready={a for a,b in phases if all((p/f"Fighter-{v}-filtered.json").is_file() for v in range(a,b+1))}
            if ready!=closed:publish(setup()[3],(p,{"Fighter",ID}));closed=ready
    publish(setup()[3],(p,{"Fighter",ID}))
if __name__=="__main__":main()

