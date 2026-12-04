"""只并行尚未签出的固定方案。主发布进程按相同签名读取结果，骰式与种子不变。"""
import argparse,hashlib,json,os,sqlite3,time
from concurrent.futures import ProcessPoolExecutor
from elemental_batch import caches,ROOT,SEED
from dpr.resource_matrix.model import LANES
from dpr.resource_matrix.engine import native,solve_class_level
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.measure import options,make_portfolios,signature,JobCache
from dpr.resource_matrix.subclasses.deployment import preparation,relevant_scopes

def sync_physical(folder,level,donor):
    """A signed physical key includes simulation inputs, sample count and seed.
    Import only committed rows inside this exact solver-revision directory."""
    target=folder/"dice"/f"Artificer-{level}.sqlite3"
    db=sqlite3.connect(target.resolve().as_uri()+"?mode=rw",timeout=90,uri=True)
    try:
        db.execute("ATTACH DATABASE ? AS peer",(donor.resolve().as_uri()+"?mode=ro",))
        with db:db.execute("INSERT OR IGNORE INTO main.dice SELECT h,v FROM peer.dice")
    finally:db.close()

def share_while_running(folder,levels):
    stamp={}
    while True:
        for lv in levels:
            for path in (folder/"prefill").glob(f"{lv}-*.sqlite3"):
                tick=path.stat().st_mtime_ns
                if stamp.get(path)==tick:continue
                try:sync_physical(folder,lv,path);stamp[path]=tick
                except sqlite3.OperationalError as e:
                    if "locked" not in str(e).lower() and "no such table" not in str(e).lower():raise
        if all((folder/f"Artificer-{lv}-all.json").is_file() for lv in levels):return
        time.sleep(45)

def keys_of(level,ports,scopes):
    keys={}
    for lane,port in ports.items():
        tags=[(i,r.deploy,r.unit_opportunity) for i,r in enumerate(port) if r.deploy or r.unit_opportunity is not None]
        if tags:
            w=relevant_scopes(scopes,{tag for _,tag,_ in tags},lane=lane)
            shape=tuple((v,tuple(sorted((tuple(sorted(s)),p) for s,p in choices.items()))) for v,choices in w.items())
            keys[lane]=(lane,signature(port),hashlib.blake2b(repr((tags,shape)).encode(),digest_size=16).digest())
        else:keys[lane]=(lane,signature(port))
    for lane in LANES[-2:]:keys[lane]=(keys[lane],keys[lane.replace("aoe","burst")])
    return {l:repr(v) for l,v in keys.items()}

def worker(task):
    folder,lv,name,opt,allowed=task
    if (folder/f"Artificer-{lv}-all.json").exists():return 0
    spec=next((s for s in catalog() if s.key==name),None)
    initial={l:native("Artificer",lv,l) for l in LANES}
    ports=make_portfolios("Artificer",lv,spec,opt,initial);scopes=preparation("Artificer",lv,spec,opt);keys=keys_of(lv,ports,scopes)
    db=sqlite3.connect(folder/f"Artificer-{lv}-lanes.sqlite3",timeout=60)
    with db:
        db.execute("CREATE TABLE IF NOT EXISTS prefill (key TEXT PRIMARY KEY, since REAL NOT NULL) WITHOUT ROWID")
    with db:
        db.execute("BEGIN IMMEDIATE")
        needed=[]
        for lane in allowed:
            k=keys[lane]
            if db.execute("SELECT 1 FROM result WHERE key=?",(k,)).fetchone():continue
            if db.execute("INSERT OR IGNORE INTO prefill VALUES (?,?)",(k,time.time())).rowcount:needed.append(lane)
    if not needed:db.close();return 0
    # Separate write caches per process. Read-only reuse of the main worker's
    # committed numeric rows avoids contention with a simultaneously running job.
    cache_dir=folder/"prefill";cache_dir.mkdir(exist_ok=True)
    child=JobCache(cache_dir/f"{lv}-{os.getpid()}.sqlite3")
    donor=folder/"dice"/f"Artificer-{lv}.sqlite3"
    if donor.is_file():
        reader=sqlite3.connect(donor.resolve().as_uri()+"?mode=ro",uri=True,timeout=60)
        for k,v in reader.execute("SELECT h,v FROM dice"):
            if k not in child.values:child.values[k]=json.loads(v)
        reader.close()
    try:
        _,_,found=solve_class_level("Artificer",lv,256,8192,SEED,portfolios=ports,simulation=child,lanes=needed,party=True,deployments=scopes)
        with db:
            db.executemany("INSERT OR IGNORE INTO result VALUES (?,?)",[(keys[l],json.dumps(found[l],ensure_ascii=False,separators=(",",":"))) for l in needed])
    finally:
        with db:db.executemany("DELETE FROM prefill WHERE key=?",[(keys[l],) for l in needed])
        db.close();child.db.close()
    sync_physical(folder,lv,cache_dir/f"{lv}-{os.getpid()}.sqlite3")
    return len(needed)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--workers",type=int,default=6);p.add_argument("--levels",type=int,nargs="+",default=[20,19]);p.add_argument("--share-only",action="store_true")
    a=p.parse_args();_,folder=caches();jobs=[]
    if a.share_only:share_while_running(folder,a.levels);raise SystemExit
    for spec in reversed([s for s in catalog() if s.cls=="Artificer"]):
        options_by_level={lv:[k for k in reversed(options("Artificer",lv,spec)) if "@elements" in k] for lv in a.levels}
        for i in range(max(map(len,options_by_level.values()))):
            for lv,choices in options_by_level.items():
                if i>=len(choices):continue
                for lanes in (("close_aoe","ranged_aoe"),("close_sustained","ranged_sustained"),("close_burst","ranged_burst")):
                    jobs.append((folder,lv,spec.key,choices[i],lanes))
    from concurrent.futures import as_completed
    done=0
    with ProcessPoolExecutor(a.workers) as pool:
        futures=[pool.submit(worker,j) for j in jobs]
        for i,f in enumerate(as_completed(futures),1):
            done+=f.result()
            if i%30==0:print(i,"/",len(jobs),"，新增已签出的分项",done,flush=True)
