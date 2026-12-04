"""保存每个子职各阶段实测差量、真实换档及逐级证据。"""
import argparse,gzip,hashlib,json,os,re
from functools import lru_cache
from itertools import product
from dataclasses import replace
from collections import defaultdict,Counter
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
from sourcebook import HERE,BASE,SUBS,write,feature_name,groups,ROOT,PARTS
from actor import Subject,available_cards,investment_choices
from registry import MODES,NOTES,RULES,EXPANDED_PICKS
from trial import PANEL,affected,adjust,career_weights,AXES,WEIGHTS,WINDOWS,PRIMARY,weights,Card,R,ONE,Z,F,CLASSES,TIER_LEVELS,tier,band
from corpus import variants
from common import read
from days import schedules,SHELLS,DAYS
from specialty import more,case_axes
from revisions import complete,current

@lru_cache(None)
def cached_parent(cls,lv,w,gear,var,axis):
    return PANEL[axis](Card(cls,lv,w,gear,variant=var))

@lru_cache(None)
def fixed_panel(c,axis):
    return more(c,axis,adjust(c,axis,PANEL[axis](c)))

def evaluated(key):
    spec=SUBS[key];cn=CLASSES[spec.cls]
    parent={ (int(r["Tier"]),r["分项"]):r for r in read(BASE/"base-scores.csv") if r["职业"]==cn}
    modes=MODES[key];charts=groups(spec)
    cells=defaultdict(lambda:[F(0),F(0)])
    levels=defaultdict(lambda:[F(0),F(0),Counter(),F(0),F(0),F(0)])
    witnesses={};active=set();seats=defaultdict(lambda:[0.,0.,0.])
    preplanned=spec.file_class in ("deathknight","demonhunter") or spec.cls=="Fighter" and spec.short in ("Psi Warrior","Arcane Archer","Eldritch Knight")
    for lv in range(1 if preplanned else 3,21):
        t=tier(lv)
        new=career_weights(key,lv);old=dict(variants(spec.cls,lv));redistribute=dict(new)!=old
        matched={var:var if var in old else var.partition("·塑能")[0] for var,_ in new}
        groupsums=Counter()
        for var,p0 in new:groupsums[matched[var]]+=p0
        if set(groupsums)!=set(old):
            # Different ASI timing can eliminate a cohort from the base (EK/AT have
            # no native spellcasting); all paired original weight must be present.
            raise ValueError((key,lv,"unpaired career"))
        for var,p0 in new:
            refvar=matched[var]
            for branch,mode,(invest,adoption) in product(range(len(charts)),modes,investment_choices(key)):
                share=p0*adoption/(len(charts)*len(modes))
                initial=Subject(spec.cls,lv,variant=var,key=key,branch=branch,mode=mode,invest=invest)
                count_as_delta=set(range(11)) if redistribute else affected(initial)|case_axes(initial)
                for w,gear in product(WINDOWS,PRIMARY):
                    v=replace(initial,window=w,stock=gear)
                    cards=available_cards(v)
                    relevant=count_as_delta if len(cards)==1 else count_as_delta.union(*(affected(x)|case_axes(x) for x in cards))
                    active.update((t,i) for i in relevant)
                    weight=share*weights(t)[PRIMARY.index(gear)]/4
                    for ax in sorted(relevant):
                        baseline=cached_parent(spec.cls,lv,w,gear,refvar,ax)
                        answers=[fixed_panel(candidate,ax) for candidate in cards]
                        for i,a in enumerate(baseline):
                            ix=max(range(len(cards)),key=lambda j:answers[j][i].p)
                            b=answers[ix][i];actual=cards[ix]
                            if not ZERO<=b.p<=1:raise ValueError((key,lv,AXES[ax],b))
                            diff=(b.p-a.p*old[refvar]/groupsums[refvar])*weight;cell=cells[t,ax]
                            cell[0]+=WEIGHTS[i]*diff
                            paired=weight*old[refvar]/groupsums[refvar]
                            raw=levels[lv,ax,i];raw[0]+=weight*a.p;raw[1]+=weight*b.p;raw[3]+=weight;raw[4]+=paired*a.p;raw[5]+=paired
                            if a.p!=b.p:
                                raw[2][b.why]+=weight
                                selection=mode if mode==actual.mode else mode+"→"+actual.mode
                                candidate=(abs(b.p-a.p),lv,w,gear,var+("·选扩表" if invest and key in EXPANDED_PICKS and EXPANDED_PICKS[key] else ""),selection,str(a.p),str(b.p),a.why,b.why,charts[actual.branch].get("name",""))
                                if candidate[0]>witnesses.get((t,ax),(0,))[0]:witnesses[t,ax]=candidate
    rows=[];detail=[];examples=[]
    for t,(lo,hi) in enumerate(TIER_LEVELS,1):
        for ax,label in enumerate(AXES):
            old=parent[t,label];before=F(old["实值"]);b=F(old["替补达成%"]);u=F(old["整卡达成%"])
            changed=cells[t,ax][0]/(hi-lo+1);after=100*(u+changed-b)/(100-b)
            if (t,ax) not in active:status="引用底盘"
            else:status="已测差量" if after!=before else "同题复核同值"
            rows.append([key,cn,spec.cn,t,label,str(before),str(after),str(after-before),old["试读档"],
                         band(after) if after else "本组零增量",status])
            for lv in range(lo,hi+1):
                for i in range(4):
                    if (lv,ax,i) not in levels:continue
                    a,c,win,coverage,original,oldcoverage=levels[lv,ax,i]
                    if a!=c or c!=original or win:
                        detail.append([key,lv,t,label,"ABCD"[i],coverage,a/coverage,c/coverage,c-a,a-original,c-original,"／".join(str(k) for k,_ in win.most_common(3))])
            if (t,ax) in witnesses:
                _,lv,w,gear,var,mode,p,q,first,last,br=witnesses[t,ax]
                examples.append([key,t,label,lv,w,gear,var,mode,br,p,q,first,last])
    location=PARTS/spec.cls
    location.mkdir(exist_ok=True,parents=True)
    stem=hashlib.sha256(key.encode()).hexdigest()[:12]
    def save(suffix,cols,records):write(location/(stem+"-"+suffix+".csv"),cols.split(),records)
    save("aspects","身份 职业 子职 Tier 分项 底盘实值 子职实值 差值 底盘试读 子职试读 核算状态",rows)
    save("checks","身份 等级 Tier 分项 题目 入围配置占比 同配置底盘成功率 同配置子职成功率 同配置净增 构筑份额差 全配置净增 主要路线",detail)
    save("witnesses","身份 Tier 分项 等级 准备 配发 人物卡 形态 法表 底盘成功率 子职成功率 底盘用途 子职实际用途",examples)
    complete(key,"aspects")
    return key,len(detail)

ZERO=F(0)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--classes",nargs="+");p.add_argument("--workers",type=int,default=3);p.add_argument("--force",action="store_true");a=p.parse_args()
    targets=[k for k in NOTES if (not a.classes or SUBS[k].cls in a.classes) and (a.force or not current(k,"aspects"))]
    with ProcessPoolExecutor(a.workers,max_tasks_per_child=1) as pool:
        for f in as_completed([pool.submit(evaluated,k) for k in targets]):print(*f.result(),flush=True)
