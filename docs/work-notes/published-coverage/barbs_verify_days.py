"""Compare the independent paired runner with the normal day/field entry points for the same actors."""
import argparse
import os
import subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from barbs_results import WORK,packed,_load
from library import write

KEYS=("Ref","Bard","Bard@paid-drops","Sorcerer","Wizard","Cleric")


def sample(engine,lv,n):
    base=WORK/"inputs-annotated/official";t=1+(lv>=5)+(lv>=11)+(lv>=17);area="quality-"+engine.name
    env={**os.environ,"DND5R_TRIAL_CACHE":str(base),"DND5R_BARBS":"on"}
    names="keys="+"|".join(KEYS);levels="levels="+str(lv);times="days="+",".join(map(str,range((t-1)*5,t*5)))
    for rep,seed in enumerate((870251,1208749)):
        dest=f"{area}/day{rep}"
        cmd=["node",str(engine/"tier-adventure-days/trial/roll.mjs"),levels,names,times,"n="+str(n),"screen=160",
             f"seed={seed}","train=290117","run="+dest]
        subprocess.run(cmd,env=env,check=True,capture_output=True)
    cmd=["node",str(engine/"tier-adventure-days/field-trial/roll.mjs"),levels,names,"n="+str(n),"screen=128","folder="+area+"/field"]
    subprocess.run(cmd,env=env,check=True,capture_output=True)


def compare(engine,lv,study):
    plans,raw=_load("official","standard",lv,study);root=WORK/"inputs-annotated/official"/("quality-"+engine.name)
    n=raw["n"];out=[]
    for rep in range(2):
        doc=packed(root/f"day{rep}"/f"level-{lv}.json.gz")
        if n!=doc["n"]:raise ValueError("统一核验样本数不符")
        controls={(r["key"],r["day"],r["shell"]):r for r in doc["rows"]};count=0;largest=0.;choices=0
        for row in raw["days"]:
            who,di,s,j=row[:4]
            if who not in KEYS or j!=rep:continue
            if plans["days"][j][f"{who}|{di}|{s}"][1]!="original" and lv>=7:continue
            reference=controls[who,di,s]
            got=[(x+y)/n for x,y in zip(row[10],row[5],strict=True)]
            diff=max(abs(x-y) for x,y in zip(got,reference["means"][:6],strict=True));largest=max(largest,diff)
            choices+=row[11][1]!=reference["policy"];count+=1
            if diff>2e-10 or row[11][1]!=reference["policy"]:raise ValueError(("日程直接回放不符",lv,who,di,s,j,diff,row[11],reference["policy"]))
        out.append((lv,"五日",rep,count,choices,largest))
    doc=packed(root/"field"/f"level-{lv}.json.gz")
    controls={(r[0],r[2],r[3],r[4]):r for r in doc["data"]};count=0;largest=0.;choices=0
    for row in raw["fields"]:
        who,i,c,h,j=row[:5]
        if who not in KEYS:continue
        reference=controls[who,i,c,h];got=(row[11]+row[6])/n
        diff=abs(got-reference[6+j]);largest=max(largest,diff);choices+=row[12][1]!=reference[5];count+=1
        if diff>2e-10 or row[12][1]!=reference[5]:raise ValueError(("岗位直接回放不符",lv,who,i,c,h,j,diff,row[12],reference[5]))
    return [*out,(lv,"17岗位",2,count,choices,largest)]


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=("sample","compare"));p.add_argument("--engine",required=True,type=Path)
    p.add_argument("--levels",nargs="+",type=int,default=[1,6]);p.add_argument("--n",type=int,default=2048)
    p.add_argument("--study",default="official-confirmation");a=p.parse_args()
    if a.mode=="sample":
        with ThreadPoolExecutor(2) as pool:list(pool.map(lambda l:sample(a.engine,l,a.n),a.levels))
    else:
        results=[r for l in a.levels for r in compare(a.engine,l,a.study)]
        write("barbs-normal-entry-checks.csv",["等级","项目","确认批次","同卡同世界比较数","策略分歧","最大绝对误差"],results)
        print(results)
