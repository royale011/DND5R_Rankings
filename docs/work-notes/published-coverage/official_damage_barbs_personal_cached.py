"""Sign unmeasured personal cards when a paid physical menu has already been solved exactly."""
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
import argparse
import json
import sqlite3

from official_damage_barbs_inputs import SCRATCH,OUT,entry,original,key_digest,save
from official_damage_barbs_publish import load
from official_damage_barbs_run import stamp,archived
from official_damage_barbs_reserved import applicable,receipt,portfolio
from official_damage_barbs_kernel import program
from official_damage_barbs_actions import options
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import Access,LANES
from dpr.resource_matrix.scoring import fits
from dpr.resource_matrix.subclasses import measure
from dpr.resource_matrix.subclasses.adoption import probabilities
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.deployment import preparation


def one(cls,lv):
    import official_damage_barbs_run as runner
    rules=stamp();physical=program()[1];folder=SCRATCH/('personal-'+rules[:16]);base=archived(cls,lv)
    live=original();specs={s.key:s for s in catalog()}
    wanted=[k for k in base if (k,lv,LANES[0]) in live and entry(k,lv)[0]]
    if not wanted:return cls,lv,0,0,0,0
    db=sqlite3.connect(folder/f'{cls}-{lv}-decision.sqlite3',timeout=90)
    try:
        db.execute('CREATE TABLE IF NOT EXISTS costs(k TEXT PRIMARY KEY,v TEXT NOT NULL) WITHOUT ROWID')
        known={h:json.loads(v) for h,v in db.execute('SELECT k,v FROM costs')};added=0;left=[]
        for k in wanted:
            f=folder/(key_digest(k)[:18]+f'-{lv}.json.gz')
            signed=load(f) if f.is_file() else None
            if not signed or applicable(k,lv) and signed.get('sourceReaction')!=receipt():left.append(k);continue
            if (signed['rules'],signed['dice'],signed['who'],signed['level'])!=(rules,physical,k,lv):raise ValueError(('个人来源不同',f))
            for opt,w,l,old,fresh,kind,h in signed['parts']:
                value=fresh,kind,h
                if h in known:
                    if fresh!=known[h][0]:raise ValueError(('同一付费菜单有两个未舍入实值',cls,lv,h))
                    continue
                known[h]=value
                with db:db.execute('INSERT OR IGNORE INTO costs VALUES (?,?)',(h,json.dumps(value,ensure_ascii=False)))
                added+=1
        if not left:return cls,lv,len(known),added,0,0
        init={l:engine.native(cls,lv,l) for l in LANES};eligible=[];scanned=0
        for k in left:
            paid,fees,raw=entry(k,lv);payer=next(iter(fees));spec=specs.get(k);ok=True;scanned+=1
            for opt,w in probabilities(cls,lv,spec).items():
                if not w:continue
                ps=portfolio(k,lv,measure.make_portfolios(cls,lv,spec,opt,init));sc=preparation(cls,lv,spec,opt)
                signatures=measure.lane_keys(ps,sc)
                for lane in LANES:
                    h=key_digest([cls,lv,lane,payer,repr(signatures[lane]),physical])
                    if h in known:continue
                    compare=(lane,lane.replace('aoe','burst')) if lane.endswith('aoe') else (lane,)
                    for use in compare:
                        allowed=[r for r in ps[use] if fits(r.access,Access(1))]
                        if options(cls,lv,use,allowed,True,payer)!=allowed:ok=False;break
                    if not ok:break
                if not ok:break
            if ok:eligible.append(k)
        if eligible:
            class NoDice:
                def __init__(self,path):pass
                def __call__(self,*a):raise ValueError(('仅候选签名任务意外索取新样本',cls,lv))
                def close(self):pass
            def deferred(*args):raise ValueError(('已复用菜单意外请求新的粗筛',cls,lv))
            old_stream,old_evaluate=runner.Stream,runner.evaluate;runner.Stream=NoDice;runner.evaluate=deferred
            try:runner.personal_sample(cls,lv,eligible)
            finally:runner.Stream=old_stream;runner.evaluate=old_evaluate
        return cls,lv,len(known),added,scanned,len(eligible)
    finally:db.close()


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--levels',type=int,nargs='+',default=(20,19,18,17,16,15,14,13,12,11,10,9,8,7,6,5,4,3,2,1));a=p.parse_args()
    output=[]
    with ProcessPoolExecutor(1,max_tasks_per_child=1) as pool:
        tasks=[pool.submit(one,c,l) for l in a.levels for c in ('Bard','Sorcerer','Wizard')]
        for f in tasks:
            r=f.result();output.append(r);print('付费菜单签名',r,flush=True)
    save(OUT/'official-barbs-dpr-strict-personal-reuse.csv',('职业','等级','已核相同候选','从独立卡补入','待签身份','仅靠同一付费菜单签出身份'),output)
