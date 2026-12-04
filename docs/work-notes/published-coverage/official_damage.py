"""Replay the frozen official campaign's D.P.R., reusing individually certified physical inputs.

A previous release and its candidate source snapshot may be supplied as an accelerator.
Without those files the same command evaluates the normal rule engine from scratch.
"""
import argparse
import atexit
import csv
import gzip
import hashlib
import json
import math
import os
import sqlite3
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import cache
from pathlib import Path
from tempfile import gettempdir

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CACHE = ROOT / "tmp/published-coverage/dpr-jobs"
DEFAULT_ARCHIVE = Path(gettempdir()) / "dnd5r-fighting-style-delta"
OFFICIAL = ROOT / "docs/work-notes/dpr-class-matrix/official"
HIST_DICE = "2931dc51ac0f5904"
OPTIONAL_RULES_DICE = {"b6d0f1104871c83d","f228ed037fafccb5","a099f69ff2f5cc47","a707e396c7b29a6f",
                       "c51513d06f1105db","0cd4cb57a7bde991"}
HIST_RULES = "9785c3419047c1c7"
KI = "查档用未舍入%"
PRIOR_CANDIDATE_RUNS=("c09b89713e018230","4b36279b82e187c3","b5e443afdcae6e1b","996b23d8452a6e50")

@cache
def prior_values():
    with (OFFICIAL / "levels.csv").open(encoding="utf-8-sig",newline="") as f:
        return {(r["身份"],int(r["等级"]),r["分项"]):float(r[KI]) for r in csv.DictReader(f)}

@cache
def key_function():
    # Use exactly the current driver's cache-key function with the historical
    # package's own deployment weights, signatures, and dataclasses.
    import ast
    from dpr.resource_matrix.subclasses import measure
    body = (ROOT/"dpr/resource_matrix/subclasses/measure.py").read_text("utf-8")
    tree=ast.parse(body)
    func=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=="lane_keys")
    env=vars(measure).copy()
    exec(compile(ast.Module(body=[func],type_ignores=[]),str(ROOT/"dpr/resource_matrix/subclasses/measure.py"),"exec"),env)
    return env["lane_keys"]

def archive_inputs(root,cls,lv):
    archives=list((root/"owner-retention/runs").glob(HIST_RULES+"-"+HIST_DICE+"-*"))
    snaps=list((root/"owner-retention/release-candidates").glob("*/snapshot"))
    if len(archives)!=1 or len(snaps)!=1:return None,None
    files=list((archives[0]/"measurements").glob("results-*"+HIST_DICE+"-*/"+f"{cls}-{lv}-all.json"))
    return (snaps[0],files[0]) if len(files)==1 else (None,None)

def seed(snapshot,source,cls,lv,dbpath):
    sys.path.insert(0,str(snapshot))
    from dpr.resource_matrix.model import CN,LANES
    from dpr.resource_matrix.engine import native
    from dpr.resource_matrix.subclasses.__main__ import fingerprint
    from dpr.resource_matrix.subclasses import measure
    from dpr.resource_matrix.subclasses.catalog import catalog
    from dpr.resource_matrix.subclasses.deployment import preparation
    from dpr.resource_matrix.subclasses.adoption import probabilities
    assert fingerprint((snapshot/"dpr/resource_matrix").rglob("*.mjs"))==HIST_DICE
    raw=json.loads(source.read_text("utf-8"));old=prior_values()
    specs={s.key:s for s in catalog()}
    initial={l:native(cls,lv,l) for l in LANES}
    db=sqlite3.connect(dbpath,timeout=120)
    db.execute("CREATE TABLE IF NOT EXISTS result (key TEXT PRIMARY KEY,value TEXT NOT NULL) WITHOUT ROWID")
    accepted=rejected=0
    for identity,row in raw.items():
        if identity in ("Wizard/Bladesinging/TCE","Fighter/Purple Dragon Knight (Banneret)/SCAG","Warlock/The Celestial/XGE"):continue
        spec=specs.get(identity)
        weights=probabilities(cls,lv,spec)
        # Artificer gained a permanent elemental career after this release.
        # Changed cells fall through to the actual solver.
        attest={lane for lane in LANES if (v:=old.get((identity,lv,CN[lane]))) is not None and
                abs(v-math.fsum(w*row[o][lane]["base"] for o,w in weights.items()))<=1e-9}
        if not attest:continue
        for opt,by_lane in row.items():
            ports=measure.make_portfolios(cls,lv,spec,opt,initial)
            keys=key_function()(ports,preparation(cls,lv,spec,opt))
            for lane in attest:
                desc=repr(keys[lane])
                prior=by_lane[lane]
                info=json.dumps(prior,ensure_ascii=False,separators=(",",":"))
                db.execute("INSERT OR IGNORE INTO result VALUES (?,?)",(desc,info))
                accepted+=1
            rejected+=len(LANES)-len(attest)
        db.commit()
    db.close()
    return accepted,rejected

@cache
def setup():
    sys.path.insert(0,str(ROOT))
    from dpr.resource_matrix.model import CASES
    from dpr.resource_matrix.engine import SEED
    from dpr.resource_matrix.subclasses.__main__ import cache_directories
    return cache_directories(CACHE,256,8192,SEED,list(CASES))

_SAMPLING_CLASS=""
_RESTORE_PALADIN=None
def bounded_dice(cls=""):
    """The same numeric routine with indexed reads and a bounded resident cache."""
    global _SAMPLING_CLASS,_RESTORE_PALADIN
    if cls!=_SAMPLING_CLASS:
        if _RESTORE_PALADIN is not None:
            _RESTORE_PALADIN()
            _RESTORE_PALADIN=None
        if cls=="Paladin":
            from official_damage_paladin_router import install
            try:_RESTORE_PALADIN=install(cls)
            except ValueError:pass  # A different source fingerprint uses the canonical scorer.
    _SAMPLING_CLASS=cls
    from dpr.resource_matrix.subclasses import measure
    if getattr(measure.JobCache,"bounded",False):return
    from dpr.resource_matrix import engine
    from official_damage_accelerate import approved_runner
    approved=approved_runner()
    worker=None;running=None
    def stop():
        nonlocal worker
        if worker is None:return
        try:
            if worker.poll() is None:
                worker.stdin.close()
                try:worker.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    worker.terminate();worker.wait()
        finally:worker=None
    def roll(jobs,samples,seed):
        nonlocal worker,running
        if not jobs:return []
        optimized=approved and _SAMPLING_CLASS in ("Paladin","Fighter","EldritchKnight","Ranger","Rogue","Barbarian","Monk")
        program=approved if optimized else ROOT/"dpr/resource_matrix/simulate.mjs"
        if worker is not None and running!=program:stop()
        if worker is None or worker.poll() is not None:
            worker=subprocess.Popen(["node",str(program),"--stream"],
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                text=True,encoding="utf-8",bufsize=1)
            running=program
            info=CACHE/"runtime";info.mkdir(parents=True,exist_ok=True)
            (info/f"node-{os.getpid()}.json").write_text(json.dumps(dict(parent=os.getpid(),node=worker.pid,
                cls=_SAMPLING_CLASS,kernel="verified-weapon" if optimized else "canonical",time=time.time())),encoding="utf8")
        payload=json.dumps(dict(trials=samples,seed=seed,jobs=jobs),separators=(",",":"))
        try:
            worker.stdin.write(payload+"\n");worker.stdin.flush()
            raw=worker.stdout.readline()
            if not raw:raise RuntimeError("留驻投骰进程提前退出")
            response=json.loads(raw)
            if "error" in response:raise RuntimeError(response["error"])
            if len(response["values"])!=len(jobs):raise ValueError("投骰结果数量不符")
            return response["values"]
        except (OSError,ValueError,RuntimeError):
            stop();raise
    atexit.register(stop)
    engine.node=measure.node=roll
    class Bounded(measure.JobCache):
        bounded=True
        def __init__(self,path,certified_dice=()):
            self.db=sqlite3.connect(path,timeout=120)
            self.db.execute("CREATE TABLE IF NOT EXISTS dice(h BLOB PRIMARY KEY,v TEXT NOT NULL) WITHOUT ROWID")
            self.values={}
            self.priors=[self.db]
            for source in certified_dice:
                if source.is_file() and source!=Path(path):
                    self.priors.append(sqlite3.connect(source.as_uri()+"?mode=ro",uri=True))
        def numeric(self,jobs,samples,seed):
            result=super().numeric(jobs,samples,seed)
            if len(self.values)>50000:self.values.clear()
            return result
        def close(self):
            for db in self.priors:db.close()
    measure.JobCache=Bounded

def run_one(task):
    from official_damage_claim import claim
    cls,lv,_,_,_,_,folder=task
    target=folder/f"{cls}-{lv}-all.json"
    if target.is_file():return str(target)
    with claim(CACHE,folder,cls,lv) as acquired:
        if not acquired:return None
        return calculate_one(task)

def calculate_one(task):
    cls,lv,arc,use_archive,dice,curr,cachepath=task
    sys.path.insert(0,str(ROOT))
    from dpr.resource_matrix.engine import SEED
    from dpr.resource_matrix.subclasses.measure import compute
    bounded_dice(cls)
    output=cachepath/f"{cls}-{lv}-all.json"
    if output.is_file():return str(output)
    runtime=CACHE/"runtime";runtime.mkdir(parents=True,exist_ok=True)
    marker=runtime/f"worker-{os.getpid()}.json"
    start=time.time();cpu=time.process_time()
    marker.write_text(json.dumps(dict(pid=os.getpid(),cls=cls,level=lv,start=start,rules=cachepath.name)),encoding="utf8")
    # Early batches saw checklist edits and the incremental rule audit. Only
    # content-addressed candidates and their witnessed prior checks transfer.
    # Current candidates still have to reconstruct the complete key.
    lane_name=f"{cls}-{lv}-lanes.sqlite3"
    seed_name=f"{cls}-{lv}-verified-seed.json"
    old_lanes=[p for version in PRIOR_CANDIDATE_RUNS for p in CACHE.glob("results-"+version+"-*/"+lane_name)]
    if cls=="Fighter":
        old_lanes+=list(CACHE.glob("results-65795fc947768e03-*/sorrow-only/"+lane_name))
    if old_lanes and not (cachepath/f"{cls}-{lv}-local-inputs.json").exists():
        db=sqlite3.connect((cachepath/lane_name).as_uri(),uri=True,timeout=120)
        try:
            db.execute("CREATE TABLE IF NOT EXISTS result (key TEXT PRIMARY KEY,value TEXT NOT NULL) WITHOUT ROWID")
            for other in old_lanes:
                if other.resolve()==(cachepath/lane_name).resolve():continue
                db.execute("ATTACH DATABASE ? AS prior",(other.as_uri()+"?mode=ro",))
                db.execute("INSERT OR IGNORE INTO result SELECT key,value FROM prior.result")
                db.commit()
                db.execute("DETACH DATABASE prior")
                if use_archive and (other.parent/seed_name).is_file():
                    (cachepath/seed_name).write_bytes((other.parent/seed_name).read_bytes())
        finally:db.close()
        (cachepath/f"{cls}-{lv}-local-inputs.json").write_text(json.dumps([p.parent.name for p in old_lanes]),encoding="utf-8")
    sources=[]
    snapshot,raw=archive_inputs(arc,cls,lv) if use_archive else (None,None)
    if snapshot and dice in OPTIONAL_RULES_DICE:
        cache_db=cachepath/f"{cls}-{lv}-lanes.sqlite3"
        done=cachepath/f"{cls}-{lv}-verified-seed.json"
        if not done.is_file():
            run=subprocess.run([sys.executable,"-B","-X","utf8",str(Path(__file__).resolve()),"--seed-lanes",
                str(snapshot),str(raw),cls,str(lv),str(cache_db)],capture_output=True,encoding="utf-8")
            if run.returncode:raise RuntimeError(run.stderr)
            done.write_text(run.stdout.strip(),encoding="utf-8")
        mirror=Path(gettempdir())/"dnd5r-official-dpr"/("dice-"+HIST_DICE)
        stores=[CACHE/("dice-"+v) for v in sorted(OPTIONAL_RULES_DICE) if v!=dice]
        certified=CACHE/"dice-b6d0f1104871c83d"/f"{cls}-{lv}.sqlite3"
        sources=[p/f"{cls}-{lv}.sqlite3" for p in stores]
        if not certified.is_file() or not (HERE/"dpr-dice-certificate.csv").is_file():
            sources+=[mirror/f"{cls}-{lv}.sqlite3",*(p/f"{cls}-{lv}.sqlite3" for p in (arc/"ring-next/runs").glob("*"+HIST_DICE+"*/dice-"+HIST_DICE))]
    result=compute((cls,lv,256,8192,SEED,cachepath,curr,"all",None,sources))
    marker.write_text(json.dumps(dict(pid=os.getpid(),cls=cls,level=lv,start=start,finish=time.time(),
                                      python_cpu=time.process_time()-cpu,rules=cachepath.name)),encoding="utf8")
    return result

def linked_audits():
    # The parent process waits here while its one child does the numerical work.
    # This reserves a single CPU slot for the downstream named counterfactuals.
    for name,args in (("official_damage_nova_pair.py",()),("official_damage_egw.py",()),
                      ("official_damage_egw.py",("--both",))):
        subprocess.run([sys.executable,"-B","-X","utf8",str(HERE/name),*args],check=True)

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--seed-lanes",nargs=5)
    cli.add_argument("--workers",type=int,default=6)
    cli.add_argument("--classes",nargs="+")
    cli.add_argument("--levels",type=int,nargs="+")
    cli.add_argument("--full",action="store_true",help="skip historical acceleration")
    cli.add_argument("--archive",type=Path,default=DEFAULT_ARCHIVE)
    cli.add_argument("--export",action="store_true")
    cli.add_argument("--export-ready",action="store_true")
    cli.add_argument("--resume",action="store_true",help="已有批次的固定目录，校核公共投骰版本及正式名单后恢复")
    cli.add_argument("--pending-only",action="store_true",help="从检查点合并工位时，优先不同底盘的未完高阶任务")
    cli.add_argument("--linked-audits",action="store_true",help="在同一进程数上限内依次核算神圣新星与荒洲法表")
    args=cli.parse_args()
    if args.seed_lanes:
        p,r,c,l,db=args.seed_lanes
        print(json.dumps(seed(Path(p),Path(r),c,int(l),Path(db))));return
    common,dice,dc,folders=setup()
    manifest_path=CACHE/"active-run.json"
    if args.resume or args.export or args.export_ready:
        if manifest_path.exists():
            selected=json.loads(manifest_path.read_text("utf-8"))
            compatible=selected["dice"]==dice or {selected["dice"],dice}<=OPTIONAL_RULES_DICE
            if not compatible or selected["rules"]!=common:raise ValueError(("需要重新核对原规则",selected["rules"],common))
            folders={k:CACHE/v for k,v in selected["folders"].items()}
            if args.resume:
                dice=selected["dice"];dc=CACHE/("dice-"+dice)
    if args.export or args.export_ready:
        from official_damage_export import publish
        from official_damage_atomic import writer_lock
        with writer_lock(CACHE/"official-refresh.lock"):
            publish(folders,partial=args.export_ready)
        return
    cls=args.classes or list(folders);levels=args.levels or range(1,21)
    if not set(cls)<=folders.keys() or min(levels)<1 or max(levels)>20:cli.error("职业或等级超出正式范围")
    tasks=[(c,l,args.archive,not args.full,dice,dc,folders[c]) for l in levels for c in cls]
    if args.pending_only:
        pending={(t[0],t[1]):t for t in tasks if not (t[-1]/f"{t[0]}-{t[1]}-all.json").is_file()}
        tasks=[]
        def take(c,l):
            task=pending.pop((c,l),None)
            if task is not None:tasks.append(task)
        for l in (20,19):take("Paladin",l)
        for c in cls:
            if c!="Paladin" and any(name==c for name,l in pending):take(c,max(l for name,l in pending if name==c))
        for l in (16,18,17,15,14,13):take("Paladin",l)
        for (c,l) in sorted(tuple(pending),key=lambda k:(-k[1],k[0])):take(c,l)
    elif args.workers>=3 and len(tasks)>100:
        # Start one high-cost oath/career comparison before the end of the
        # run, while the other slots keep closing complete low-level jobs.
        heavy=next((x for x in tasks if x[0:2]==("Paladin",20)),None)
        if heavy:tasks.remove(heavy);tasks.insert(min(50,len(tasks)),heavy)
    began=(selected.get("started_utc",manifest_path.stat().st_mtime) if args.resume and manifest_path.exists() else time.time())
    manifest={"rules":common,"dice":dice,"pid":os.getpid(),"parent_pid":os.getppid(),"started_utc":began,
              "folders":{k:p.name for k,p in folders.items()}}
    manifest_path.write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    print(common,dice,len(tasks),"jobs",flush=True)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        side=pool.submit(linked_audits) if args.linked_audits else None
        work={pool.submit(run_one,t):t[:2] for t in tasks}
        for finished,f in enumerate(as_completed(work),1):
            value=f.result()
            print(finished,len(tasks),*work[f],"" if value else "已由并行工位承接",flush=True)
        if side:side.result()
        deferred=[t for t in tasks if not (t[-1]/f"{t[0]}-{t[1]}-all.json").exists()]
        while deferred:
            actual=[pool.submit(run_one,t) for t in deferred]
            for f in as_completed(actual):f.result()
            left=[t for t in deferred if not (t[-1]/f"{t[0]}-{t[1]}-all.json").exists()]
            if left and len(left)==len(deferred):time.sleep(30)
            deferred=left
if __name__=="__main__":main()

