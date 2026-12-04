"""Freeze the tested rules, then run signed independent level/setting batches."""
import argparse
import gzip
import hashlib
import json
import re
import subprocess
from concurrent.futures import FIRST_COMPLETED,ThreadPoolExecutor,as_completed,wait
import time
from pathlib import Path
from library import HERE, TMP, write_bytes

WORK=TMP/"barbs"
NOTES=HERE.parent


def sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()


def snapshot(core_engine=None):
    pending=[HERE/"barbs_runner.mjs"]
    files={}
    while pending:
        p=pending.pop().resolve()
        name=p.relative_to(NOTES).as_posix()
        if name in files:continue
        if core_engine and p!=HERE/"barbs_runner.mjs":
            frozen=core_engine/name
            if not frozen.is_file():raise ValueError(("已锁联合引擎缺少依赖",name,core_engine))
            content=frozen.read_bytes()
        else:content=p.read_bytes()
        files[name]=content
        if p.suffix!=".mjs":continue
        text=content.decode("utf8")
        for part in re.findall(r"""(?:from\s*|import\s*)["'](\.[^"']+\.mjs)["']""",text):
            pending.append(p.parent/part)
        for part in re.findall(r"""new\s+URL\(\s*["'](\.[^"']+\.json)["']\s*,\s*import\.meta\.url\s*\)""",text):
            pending.append(p.parent/part)
    manifest={k:hashlib.sha256(v).hexdigest() for k,v in sorted(files.items())}
    rev=hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()[:20]
    dest=WORK/"engines"/rev
    for n,v in files.items():
        p=dest/n;p.parent.mkdir(parents=True,exist_ok=True)
        if not p.exists():write_bytes(p,v)
        if sha(p)!=manifest[n]:raise ValueError(p)
    write_bytes(dest/"engine.json",json.dumps(manifest,indent=2).encode())
    return rev


def execute(group,region,lv,n,rev,start=0,absolute=False,parity=False,rescreen=False,anchor="legacy",input_override=None):
    root=Path(input_override) if input_override else ((WORK/"inputs-annotated/official" if group=="official" else TMP/"parity"/group.removeprefix("final-")) if parity else (WORK/"inputs"/group if group in ("official","purchases") else TMP/group))
    policies=WORK/("policies-on" if anchor=="on" else "policies")/group/region/f"level-{lv}.json.gz"
    data=root/f"level-{lv}.json.gz";world=root/"world.json.gz"
    location=WORK/"batches"/rev/group/region
    output=location/f"level-{lv}-{start}-{n}.json.gz";receipt=output.with_suffix(".receipt.json")
    screen=(160 if group=="official" else 48) if rescreen else 0
    field_screen=(128 if group=="official" else 48) if rescreen else 0
    record=dict(engine=rev,group=group,region=region,level=lv,n=n,start=start,absolute=absolute,anchor=anchor,screen=screen,field_screen=field_screen,policies=sha(policies),world=sha(world),input=sha(data))
    if receipt.is_file() and output.is_file():
        prev=json.loads(receipt.read_text("utf8"))
        if prev.get("inputs")==record and prev["output"]==sha(output):return
    command=["node",str(WORK/"engines"/rev/"published-coverage/barbs_runner.mjs"),"root="+str(TMP),"work="+str(WORK),
             f"group={group}",f"region={region}",f"lv={lv}",f"n={n}",f"start={start}",f"rev={rev}",f"absolute={int(absolute)}","input="+str(root),f"screen={screen}",f"fieldScreen={field_screen}",f"anchored={anchor}"]
    for attempt in range(3):
        p=subprocess.run(command,capture_output=True,text=True,encoding="utf8",errors="replace")
        if not p.returncode:break
        if attempt==2 or not re.search(r"EPERM|EBUSY|access is denied|resource busy",p.stderr,re.I):
            raise RuntimeError((group,region,lv,p.stderr[-2500:]))
    d=json.loads(gzip.decompress(output.read_bytes()))
    if (d["group"],d["scene"],d["lv"],d["n"],d["start"])!=(group,region,lv,n,start):raise ValueError(output)
    write_bytes(receipt,json.dumps({"inputs":record,"output":sha(output),"paired":d["simulated"],"exact_equal":d["skipped"]}).encode())


def run(args):
    rev=args.revision or snapshot(args.core_engine)
    jobs=json.loads((WORK/("purchase-jobs.json" if args.groups==["purchases"] else "jobs.json")).read_text("utf8"))
    if args.groups:jobs=[j for j in jobs if j[0] in args.groups]
    if args.regions:jobs=[j for j in jobs if j[1] in args.regions]
    if args.levels:jobs=[j for j in jobs if j[2] in args.levels]
    jobs.sort(key=lambda j:(j[0]!="official",j[1]!="standard",j[2],j[0],j[1]))
    plan=[(g,r,l,2048 if args.full and g=="official" else 512 if args.full else args.n) for g,r,l,_ in jobs]
    output=WORK/(args.label+"-plan.json")
    write_bytes(output,json.dumps({"revision":rev,"anchor":args.anchor,"jobs":plan},ensure_ascii=False,indent=1).encode())
    print("银光锐语",args.label,rev,len(jobs),"逐级环境包",flush=True)
    if args.wait_on:
        from barbs_inputs import published
        pending=list(plan);complete=0;running={}
        with ThreadPoolExecutor(args.workers) as pool:
            while pending or running:
                for task in list(pending):
                    if len(running)>=args.workers:break
                    g,region,lv,n=task;incoming=TMP/"parity"/g.removeprefix("final-")
                    p=incoming/"batches"/args.on_label/region
                    files=[p/k/f"level-{lv}.json.gz" for k in ("day0","day1","field0")]
                    receipts=[p/k/f"level-{lv}.receipt.json" for k in ("day0","day1","field0")]
                    if not all(path.is_file() for path in [*files,*receipts]):continue
                    records=published(g,lv,root=incoming,label=args.on_label,anchor="on",regions=(region,))
                    if not records:continue
                    recorded=json.loads(gzip.decompress((WORK/"policies-on"/g/region/f"level-{lv}.json.gz").read_bytes()))
                    if args.core_engine and recorded["onEngine"]!=args.core_engine.name:
                        raise ValueError(("联合执行器不等于正式开术执行器",recorded["onEngine"],args.core_engine.name))
                    pending.remove(task)
                    job=pool.submit(execute,g,region,lv,n,rev,0,args.absolute,True,args.rescreen,"on")
                    running[job]=task
                if running:
                    ready,_=wait(running,timeout=30,return_when=FIRST_COMPLETED)
                    for f in ready:
                        f.result();running.pop(f);complete+=1
                        if complete%20==0 or complete==len(plan):print(complete,len(plan),"同一正式on源",flush=True)
                elif pending:time.sleep(30)
        write_bytes(WORK/(args.label+"-complete.json"),json.dumps({"revision":rev,"count":len(jobs),"plan":sha(output)}).encode());return
    with ThreadPoolExecutor(args.workers) as pool:
        futures={pool.submit(execute,g,r,l,n,rev,0,args.absolute,args.parity,args.rescreen,args.anchor,args.input_override): (g,r,l) for g,r,l,n in plan}
        for i,f in enumerate(as_completed(futures),1):
            try:f.result()
            except BaseException:
                for other in futures:other.cancel()
                raise
            if i%20==0 or i==len(futures):print(i,len(futures),futures[f],flush=True)
    write_bytes(WORK/(args.label+"-complete.json"),json.dumps({"revision":rev,"count":len(jobs),"plan":sha(output)}).encode())


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--label",default="screen");p.add_argument("--revision");p.add_argument("--n",type=int,default=128)
    p.add_argument("--full",action="store_true");p.add_argument("--workers",type=int,default=4)
    p.add_argument("--absolute",action="store_true")
    p.add_argument("--parity",action="store_true")
    p.add_argument("--rescreen",action="store_true")
    p.add_argument("--anchor",choices=("legacy","on"),default="legacy")
    p.add_argument("--core-engine",type=Path)
    p.add_argument("--input-override",type=Path)
    p.add_argument("--wait-on",action="store_true");p.add_argument("--on-label",default="complete")
    p.add_argument("--groups",nargs="+");p.add_argument("--regions",nargs="+");p.add_argument("--levels",nargs="+",type=int)
    run(p.parse_args())
