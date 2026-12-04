"""Persist the actual two endpoints for all 46 paid-eligible source identities."""
from collections import defaultdict
from pathlib import Path
from official_func_summary import CACHE,HERE,measured,export,rows
from official_paid_apply import ready,index,alternate
from official_paid_run import SUFFIX
import json

def run():
    root=ready();assert root
    who,modes=index(root);rev=(CACHE/"revision.txt").read_text().strip();orig=CACHE/"revisions"/rev
    days=[];fields=[]
    for l in range(1,21):
        field=measured(orig,"field",l,with_purchases=False)
        before={tuple(r[:5]):r for r in field["data"]}
        for (kid,lv,i,c,locked),r in alternate(root,"original","field",l).items():
            if not kid.endswith(SUFFIX):continue
            k=kid.removesuffix(SUFFIX);old=before[k,l,i,c,locked]
            fields.append([k,l,i,c,locked,old[5],r[5],*old[6:8],*r[6:8]])
        for batch in ("measured","repeat"):
            core=measured(orig,batch,l,with_purchases=False)
            lookup={(r["key"],r["day"],r["shell"]):r for r in core["rows"]}
            for k in who:
                mode=modes[k+"|L"+str(l)]
                pod=alternate(root,mode,batch,l)
                for (key,d,s),old in lookup.items():
                    if key!=k:continue
                    nxt=pod[k+SUFFIX,d,s]
                    days.append([k,l,d,s,batch,mode,old["policy"],nxt["policy"],
                                 *[old["means"][j] for j in (0,3,4,5)],*[nxt["means"][j] for j in (0,3,4,5)]])
    export("official-paid-day-endpoints.csv.gz","身份 等级 冒险日 队伍 批次 施法策略 原岗位策略 付费岗位策略 原交付率 原首岗 原次岗 原同日双岗 付费交付率 付费首岗 付费次岗 付费同日双岗".split(),days)
    export("official-paid-field-endpoints.csv.gz","身份 等级 岗位 现场 预留动作与专注 原预选策略 付费预选策略 原甲 原乙 付费甲 付费乙".split(),fields)
    # Ward policies name their paid resources in the human-readable data.
    for label,filename in (("ward","ward-levels.csv.gz"),("alarms","alarm-levels.csv.gz")):
        actual=[]
        for r in rows(root/"controls"/filename):
            if r["身份"].endswith(SUFFIX):
                r["身份"]=r["身份"].removesuffix(SUFFIX);actual.append(r)
        cols=list(actual[0]);export("official-paid-"+label+".csv.gz",cols,([r[c] for c in cols] for r in actual))
    print(len(days),"日程端点",len(fields),"岗位端点",flush=True)

if __name__=="__main__":run()
