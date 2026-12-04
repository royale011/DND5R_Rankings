"""Assign disjoint expensive chassis/level jobs without replacing the active release manifest."""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
import json
from pathlib import Path

from official_damage import CACHE,DEFAULT_ARCHIVE,run_one,setup


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("--classes",nargs="+",default=["Paladin"])
    cli.add_argument("--levels",nargs="+",type=int,default=[19,17,18,16,15,14,13,12,11,10,9])
    cli.add_argument("--workers",type=int,default=2)
    args=cli.parse_args()
    rules,dice,numeric,_=setup()
    live=json.loads((CACHE/"active-run.json").read_text("utf8"))
    if (rules,dice)!=(live["rules"],live["dice"]):raise ValueError("主批与高阶分片的输入不符")
    tasks=[]
    for lv in args.levels:
        if not 1<=lv<=20:cli.error("等级应为1到20")
        for cls in args.classes:
            directory=CACHE/live["folders"][cls]
            if not (directory/f"{cls}-{lv}-all.json").exists():
                tasks.append((cls,lv,DEFAULT_ARCHIVE,True,dice,numeric,directory))
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        jobs={pool.submit(run_one,t):t[:2] for t in tasks}
        for f in as_completed(jobs):
            actual=f.result();print("高阶独立工位签出" if actual else "已由并行工位承接",*jobs[f],flush=True)

if __name__=="__main__":main()
