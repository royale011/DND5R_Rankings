"""Freeze the shared event runtime once and launch disjoint resumable encounter populations."""
import argparse
import hashlib
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
from library import HERE,write_bytes
from parity_inputs import WORK
from run_trial import snapshot,digest


def freeze(root):
    version,runtime,manifest=snapshot(root)
    target=root/"manifests";target.mkdir(parents=True,exist_ok=True)
    write_bytes(target/(version+".json"),json.dumps(manifest,ensure_ascii=False,indent=2,sort_keys=True).encode("utf8"))
    print(version,runtime,flush=True)
    return version


def launch(root,version,groups,workers,levels,plan_only):
    programs={"production":workers,"shelves":max(1,workers//2),"selective":1}
    def one(group):
        cmd=[sys.executable,"-X","utf8",str(HERE/"run_trial.py"),"--input",str(root/group),"--label","complete",
             "--engine",version,"--screen","48","--n","512","--harm","1024","--barbs-mode","on","--workers",str(programs[group]),
             "--levels",*(str(lv) for lv in levels)]
        if group=="shelves":cmd+=["--parent-study"]
        if group=="selective":cmd+=["--regions","standard","--tasks","day","field"]
        if plan_only:cmd+=["--plan-only"]
        subprocess.run(cmd,check=True)
        return group
    with ThreadPoolExecutor(max_workers=len(groups)) as pool:
        for job in as_completed([pool.submit(one,g) for g in groups]):print("completed",job.result(),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("step",choices=("freeze","plan","run"))
    p.add_argument("--root",type=Path,default=WORK);p.add_argument("--engine")
    p.add_argument("--groups",nargs="+",choices=("production","shelves","selective"),default=list(("production","shelves","selective")))
    p.add_argument("--workers",type=int,default=4)
    p.add_argument("--levels",nargs="+",type=int,default=list(range(1,21)))
    a=p.parse_args()
    if a.step=="freeze":freeze(a.root)
    else:launch(a.root,a.engine or freeze(a.root),a.groups,a.workers,a.levels,a.step=="plan")
