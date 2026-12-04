"""Run published official encounters under a separate, resumable input snapshot."""
import argparse
from concurrent.futures import ThreadPoolExecutor,as_completed
import gzip
import hashlib
import json
import os,time
from pathlib import Path
import re,shutil
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
TRIAL=HERE.parent/"tier-adventure-days"
CACHE=ROOT/"tmp/published-coverage/official"

def digest(data):
    return hashlib.sha256(data).hexdigest()

def snapshot():
    sources={}
    for family in ("trial","field-trial"):
        folder=TRIAL/family
        for path in sorted(folder.glob("*.mjs")):
            if not path.name.endswith("-check.mjs"):sources[f"tier-adventure-days/{family}/{path.name}"]=path
    sources["tier-adventure-days/field-trial/field-settings.json"]=TRIAL/"field-trial/field-settings.json"
    pending=[p for p in sources.values() if p.suffix==".mjs"]
    while pending:
        src=pending.pop()
        text=src.read_text("utf8")
        dependencies=re.findall(r'''\bfrom\s*["'](\.[^"']+\.mjs)["']''',text)
        dependencies+=re.findall(r'''new URL\(\s*["'](\.[^"']+\.json)["']\s*,\s*import.meta.url''',text)
        for target in dependencies:
            file=(src.parent/target).resolve()
            name=file.relative_to(HERE.parent).as_posix()
            if name not in sources:
                sources[name]=file
                if file.suffix==".mjs":pending.append(file)
    manifest={n:digest(p.read_bytes()) for n,p in sources.items()}
    manifest["profiles"]={str(l):digest((CACHE/f"level-{l}.json.gz").read_bytes()) for l in range(1,21)}
    manifest["world"]=digest((CACHE/"world.json.gz").read_bytes())
    revision=digest(json.dumps(manifest,sort_keys=True).encode())[:16]
    dest=CACHE/"revisions"/revision
    for n,p in sources.items():
        to=dest/n;to.parent.mkdir(exist_ok=True,parents=True);shutil.copyfile(p,to)
    (dest/"sources.json").write_text(json.dumps(manifest,indent=2)+"\n","utf-8")
    return revision,dest

def run_level(job):
    lv,family,rev,snap,n,screen,env,old_field=job
    root="revisions/"+rev
    if family=="field":
        folder=root+"/field";jobs=[("field-trial",["folder="+folder])]
    else:
        jobs=[("trial",["run="+root+"/measured","seed=870251","train=290117"]),
              ("trial",["run="+root+"/repeat","seed=1208749","train=290117","policies="+root+"/measured"])]
    for typ,args in jobs:
        folder=args[0].split("=",1)[1];out=CACHE/folder/f"level-{lv}.json.gz"
        if out.is_file():
            data=json.loads(gzip.decompress(out.read_bytes()))
            if data["n"]==n and data.get("screen")==screen:continue
        path=snap/"tier-adventure-days" if (snap/"tier-adventure-days").is_dir() else snap
        cmd=["node",str(path/typ/"roll.mjs"),f"levels={lv}",f"n={n}",f"screen={screen}"]
        if old_field and family=="field":
            source=CACHE/"revisions"/old_field/"field"/f"level-{lv}.json.gz"
            while not source.exists():time.sleep(12)
            before=json.loads(gzip.decompress(source.read_bytes()))
            assert before["n"]==n and before["screen"]==screen
            # Changed field activation: previously-zero Grave patients and
            # one-minute Flock setup on the supplied Warlock career. For the
            # solo-seat field, no other profile can reach either branch.
            raw=json.loads(gzip.decompress((CACHE/f"level-{lv}.json.gz").read_bytes()))
            active={i for i,p in enumerate(raw["profiles"]) if p["short"]=="Grave" or p["short"]=="Life" and p["level"]>=17 or
                    any("Flock of Familiars" in p[v] for v in ("known","flex","shortBook","longBook","free","mastery","arcanum"))}
            keys=sorted(w for w,windows in raw["families"].items() if any(i in active for stocks in windows for entries in stocks for options,_ in entries for i in options))
            if not keys:keys=["Ref"]
            subset=root+"/field-delta"
            subprocess.run([*cmd,"folder="+subset,"keys="+"|".join(keys)],env=env,check=True)
            data=json.loads(gzip.decompress((CACHE/subset/f"level-{lv}.json.gz").read_bytes()))
            assert before["seeds"]==data["seeds"] and before["training"]==data["training"]
            replacement={tuple(r[:5]):r for r in data["data"]}
            unchanged=0
            for i,row in enumerate(before["data"]):
                k=tuple(row[:5])
                if k in replacement:
                    if row[0]=="Ref":assert row==replacement[k]
                    before["data"][i]=replacement.pop(k)
                else:unchanged+=1
            assert not replacement and unchanged>0
            out.parent.mkdir(parents=True,exist_ok=True)
            before["inherit"]=dict(source=old_field,unchanged=unchanged,checked=keys)
            pending=out.with_suffix(".tmp");pending.write_bytes(gzip.compress(json.dumps(before,separators=(",",":")).encode(),mtime=0));pending.replace(out)
        else:subprocess.run([*cmd,*args],env=env,check=True)
    return f"{family} L{lv}"

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--workers",type=int,default=5);p.add_argument("--n",type=int,default=2048)
    p.add_argument("--screen",type=int,default=160);p.add_argument("--field-screen",type=int,default=128)
    p.add_argument("--revision");p.add_argument("--reuse-field")
    p.add_argument("--families",nargs="+",choices=["field","days"],default=["days","field"])
    p.add_argument("--levels",nargs="+",type=int,default=range(1,21));args=p.parse_args()
    if args.revision:rev=args.revision;snap=CACHE/"revisions"/rev
    else:rev,snap=snapshot()
    print("Snapshot",rev,flush=True)
    env={**os.environ,"DND5R_TRIAL_CACHE":str(CACHE)}
    (CACHE/"revision.txt").write_text(rev+"\n","ascii")
    jobs=[(l,f,rev,snap,args.n,args.field_screen if f=="field" else args.screen,env,args.reuse_field)
          for l in args.levels for f in args.families]
    with ThreadPoolExecutor(args.workers) as pool:
        futures=[pool.submit(run_level,j) for j in jobs]
        for i,f in enumerate(as_completed(futures),1):print(i,len(futures),f.result(),flush=True)
    (snap/"completion.json").write_text(json.dumps(dict(n=args.n,day_screen=args.screen,field_screen=args.field_screen,
        levels=list(args.levels),families=args.families),indent=2)+"\n","utf-8")
if __name__=="__main__":main()
