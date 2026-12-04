"""并发计算独立等级，每个等级和每个队伍都有同日替补。"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
CACHE=Path(os.environ.get("DND5R_TRIAL_CACHE",ROOT/"tmp/tier-adventure-days"))

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def run(args):
    directory=CACHE/args.run
    directory.mkdir(parents=True,exist_ok=True)
    names=("inputs.py","run.py",*(p.name for p in sorted(HERE.glob("*.mjs")) if not p.name.endswith("-check.mjs")))
    manifest={n:digest(HERE/n) for n in names}
    manifest["cards.json"]=digest(HERE.parent/"cards.json")
    manifest["world.json.gz"]=digest(CACHE/"world.json.gz")
    manifest["inputs"]={str(i):digest(CACHE/f"level-{i}.json.gz") for i in args.levels}
    manifest["params"]={k:v for k,v in vars(args).items() if k not in ("workers",)}
    file=directory/"run.json"
    if args.policies and (CACHE/args.policies/"in-progress.json").exists():
        raise ValueError("作为分工依据的批次尚在计算")
    manifest["policy_receipt"]=digest(CACHE/args.policies/"run.json") if args.policies else None
    pending=directory/"in-progress.json"
    same=not pending.exists() and file.is_file() and json.loads(file.read_text("utf-8"))==manifest
    pending.write_text(json.dumps(manifest,ensure_ascii=False),encoding="utf8")
    def worker(lv):
        dest=directory/f"level-{lv}.json.gz"
        if same and dest.exists():return
        cmd=["node",str(HERE/"roll.mjs"),f"levels={lv}"]
        cmd.extend(f"{k}={getattr(args,k)}" for k in ("run","n","screen","seed","condition","train"))
        if args.policies:cmd.append("policies="+args.policies)
        if args.keys:cmd.append("keys="+args.keys)
        if args.days:cmd.append("days="+args.days)
        subprocess.run(cmd,check=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for _ in pool.map(worker,args.levels):pass
    pending.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    pending.replace(file)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--run",required=True);p.add_argument("--levels",type=int,nargs="+",default=list(range(1,21)))
    p.add_argument("--workers",type=int,default=6);p.add_argument("--n",type=int,default=1024)
    p.add_argument("--screen",type=int,default=64);p.add_argument("--seed",type=int,default=870251)
    p.add_argument("--train",type=int,default=290117);p.add_argument("--condition",default="center",choices=["center","rush","open","bookFive","rodTwo","beforeDawn","secretLow","secretHigh"])
    p.add_argument("--policies");p.add_argument("--keys");p.add_argument("--days")
    args=p.parse_args();assert args.n%8==0 and args.n>=16
    run(args)
