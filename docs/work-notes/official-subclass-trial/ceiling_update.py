"""正式独立种子下复测改变的上界。旧常规配置已留有相同种子、本数的完整阶段测量。"""
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
from statistics import mean
from math import fsum
import argparse
from elemental_batch import ROOT,OUT
from sourcebook import HERE,SUBS,read,write
from dpr.resource_matrix.model import LANES,CN,TIER_LEVELS
from dpr.resource_matrix.engine import native,solve_class_level
from dpr.resource_matrix.subclasses.measure import make_portfolios,JobCache
from dpr.resource_matrix.subclasses.deployment import preparation
from dpr.resource_matrix.subclasses.adoption import probabilities
from dpr.resource_matrix.subclasses.artificer_elements import SHARE

def one(task):
    key,level,lane=task
    cache=ROOT/"tmp"/"elemental-ceiling-current";cache.mkdir(exist_ok=True)
    path=cache/(key.replace("/","-")+"-"+str(level)+"-"+lane+".txt")
    if path.is_file():return level,float(path.read_text())
    sp=SUBS[key];weights={k:v for k,v in probabilities("Artificer",level,sp).items() if "@elements" in k}
    db=JobCache(cache/f"Artificer-{level}.sqlite3")
    ini={l:native("Artificer",level,l) for l in LANES};values=[]
    for opt,w in weights.items():
        p=make_portfolios("Artificer",level,sp,opt,ini)
        _,_,out=solve_class_level("Artificer",level,512,32768,394221,portfolios=p,simulation=db,lanes=(lane,),party=True,deployments=preparation("Artificer",level,sp,opt))
        values.append(w*out[lane]["base"])
    db.db.close();v=fsum(values)/fsum(weights.values());path.write_text(repr(v),"ascii")
    return level,v

def run(key,t,lane,workers):
    start,end=TIER_LEVELS[t-1]
    if start<10:raise ValueError("本批上界拼接只适用于整个阶段采用率一致的情况")
    # Preserve this independent evidence even if the vendor publication has already been updated.
    original=HERE/"elemental-prior-ceiling.csv"
    if not original.is_file():
        prior=list(read(OUT/"official/ceiling-check.csv"));write(original.name,list(prior[0]),(list(r.values()) for r in prior))
    r=next(x for x in read(original) if x["身份"]==key and int(x["Tier"])==t and x["分项"]==CN[lane])
    if (r["复测种子"],r["复测次数"])!=("394221","32768"):raise ValueError("上界骰流不匹配")
    results={}
    with ProcessPoolExecutor(workers) as pool:
        futures=[pool.submit(one,(key,lv,lane)) for lv in range(start,end+1)]
        for f in as_completed(futures):
            lv,s=f.result();results[lv]=s;print(lv,s,flush=True)
    old=float(r["独立种子复测%"]);new=mean(results.values());both=(1-SHARE)*old+SHARE*new
    write("elemental-ceiling-retest.csv","身份 Tier 分项 基准原独立% 新固定元素路线独立% 元素份额 新独立复测% 种子 次数".split(),[[key,t,CN[lane],old,new,SHARE,both,394221,32768]])
    write("elemental-ceiling-levels.csv","身份 等级 分项 固定元素路线独立%".split(),[[key,lv,CN[lane],results[lv]] for lv in sorted(results)])
    print("新独立上界",both,flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--workers",type=int,default=3);a=p.parse_args();run("Artificer/Artillerist/EFA",3,"ranged_aoe",a.workers)
