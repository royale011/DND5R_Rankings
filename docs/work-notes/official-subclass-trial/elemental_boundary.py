"""独立骰流仅复测靠近既定档线的固定元素配置，其他已发布输入保持同一实值。"""
import argparse,json,sys
from fractions import Fraction
from math import fsum
from statistics import mean
from elemental_batch import ROOT,caches,OUT,SEED
from sourcebook import HERE,SUBS,read,write
from dpr.resource_matrix.model import LANES,CN,TIER_LEVELS
from dpr.resource_matrix.engine import native,solve_class_level
from dpr.resource_matrix.subclasses.adoption import probabilities
from dpr.resource_matrix.subclasses.deployment import preparation
from dpr.resource_matrix.subclasses.measure import make_portfolios,JobCache
from dpr.resource_matrix.scoring import grade

def measure_level(args):
    key,lv,lane,samples,directory=args
    dest=ROOT/"tmp"/"elemental-independent-20261130";dest.mkdir(exist_ok=True)
    stored=dest/f"{directory.name}-{key.replace('/','-')}-{lv}-{lane}-{samples}.json"
    if stored.exists():return json.loads(stored.read_text())
    spec=SUBS.get(key);row=json.loads((directory/f"Artificer-{lv}-all.json").read_bytes())[key]
    opts=probabilities("Artificer",lv,spec);initial={l:native("Artificer",lv,l) for l in LANES}
    base=fsum(w*row[k][lane]["base"] for k,w in opts.items());value=base
    db=JobCache(dest/f"{key.replace('/','-')}-{lv}.db")
    for k,w in opts.items():
        if "@elements" not in k:continue
        port=make_portfolios("Artificer",lv,spec,k,initial);prep=preparation("Artificer",lv,spec,k)
        _,_,result=solve_class_level("Artificer",lv,512,samples,SEED^0x549D19,portfolios=port,simulation=db,lanes=(lane,),party=True,deployments=prep)
        value+=w*(result[lane]["base"]-row[k][lane]["base"])
    db.db.close();stored.write_text(json.dumps([base,value]))
    return base,value

def check_cell(key,t,lane,samples,workers=1):
    _,directory=caches();lo,hi=TIER_LEVELS[t-1]
    jobs=[(key,lv,lane,samples,directory) for lv in range(lo,hi+1)]
    if workers<=1:results=list(map(measure_level,jobs))
    else:
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(workers) as pool:results=list(pool.map(measure_level,jobs))
    original,total=zip(*results)
    prim=mean(original);independent=mean(total)
    rows=[[key,t,CN[lane],samples,prim,independent,independent-prim,grade(lane,prim,t),grade(lane,independent,t)]]
    name="boundary-"+key.replace("/","-")+"-T"+str(t)+"-"+lane+".csv"
    write(name,"身份 Tier 分项 独立样本数 正式值% 独立复投% 差pp 正式档 复投档".split(),rows)
    print(rows)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("key");p.add_argument("tier",type=int);p.add_argument("lane",choices=LANES)
    p.add_argument("--samples",type=int,default=32768);p.add_argument("--workers",type=int,default=1);a=p.parse_args();check_cell(a.key,a.tier,a.lane,a.samples,a.workers)
