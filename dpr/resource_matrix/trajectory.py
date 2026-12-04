"""How quickly a three-turn, single-fight budget actually removes a High target."""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from .__main__ import write_csv
from .engine import SEED, extend, native, node, rough
from .holdouts import turret
from .martial import weapon_routes
from .model import Access, CASES, OUT, Route, targets
from .scoring import VIEWS, fits
from .spells import spell_routes

POLICIES={"均衡":(1/3,1/3,1/3),"抢首轮":(.6,.3,.1),"看第三轮":(.1,.2,.7),"只看第三轮":(0,0,1)}


def once_per_fight(cls,lv,lane):
    martial="Fighter" if cls=="EldritchKnight" else cls
    extras=weapon_routes(martial,lv,lane,True)+spell_routes(cls,lv,lane,True)
    if cls=="ValorTurret":extras+=turret(lv,lane,True)
    # The duplicate class routines never acquire regular status due solely to
    # one-fight spell/focus budgets. The actual ordinary versions remain candidates.
    extras=[r.variant(access=replace(r.access,spend=1)) for r in extras if len(r.turns)==3]
    if martial=="Fighter" and lv>=17:
        for r in weapon_routes("Fighter",lv,lane,True):
            if "如潮" in r.name:
                extras.append(r.variant(name=r.name+"·两轮各一次",turns=[r.turns[0],r.turns[0],r.turns[2]],
                              ledger=r.ledger+" 本场有两次如潮，每个回合至多一次。"))
    return extras


def calculate(cls,lv,coarse=640,final=24576):
    jobs=[];ident={};groups={}
    for side in ("close","ranged"):
        lane=side+"_sustained"; high=targets()[lv,side+"_burst"]
        base=native(cls,lv,lane)+once_per_fight(cls,lv,lane)
        options=extend(cls,lv,lane,base,high)
        pairs=[]
        for r in options:
            if len(r.turns)!=3 or r.access.special>=2:continue
            j=dict(target=high,turns=r.turns,boon=lv>=19 and cls!="ValorTurret" and r.boon,
                   salt=lv*29+int(side=="close"),report=True,trajectory=True)
            k=json.dumps(j,sort_keys=True,separators=(",",":"))
            if k not in ident:ident[k]=len(jobs);jobs.append(j)
            pairs.append((r,ident[k]))
        for group in ("N","own","A","Xs","Xt"):
            groups[side,group]=[(r,i) for r,i in pairs if fits(r.access,VIEWS[group])]
    first=node(jobs,coarse,SEED^31933)
    def metric(x,w):
        return sum(p*d for p,d in zip(w,x[7:10]))
    shortlisted={}
    for key,cases in groups.items():
        for name,weights in POLICIES.items():
            by_job={}
            for r,i in cases:by_job.setdefault(i,r)
            picked=sorted(by_job,key=lambda i:metric(first[i],weights),reverse=True)[:6]
            shortlisted[key,name]=[(by_job[i],i) for i in picked]
    ids=sorted({i for ps in shortlisted.values() for _,i in ps})
    measured=dict(zip(ids,node([jobs[i] for i in ids],final,SEED^77191)))
    rows=[]
    for ((side,case),name),ps in shortlisted.items():
        weights=POLICIES[name]
        r,i=max(ps,key=lambda u:metric(measured[u[1]],weights))
        data=measured[i];hp=targets()[lv,side+"_burst"]["hp"]
        raw=data[4:7];cap=data[7:10];kill=data[10:13]
        assert len(kill)==3 and cap[0]<=cap[1]+1e-9 and cap[1]<=cap[2]+1e-9
        rows.append([CASES[cls],lv,"近" if side=="close" else "远",case,name,r.name,r.reach,hp,
                     *raw,*cap,*[100*c/hp for c in cap],*[100*p for p in kill],
                     100*(cap[2]-cap[1])/hp,100*metric(data,weights)/hp,r.ledger])
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--workers",type=int,default=5)
    a=p.parse_args()
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        futures=[pool.submit(calculate,c,lv) for c in CASES for lv in range(1,21)]
        rows=[r for f in futures for r in f.result()]
    write_csv(OUT/"high-three-rounds.csv",["职业","等级","距离","资源","时限假设","同一条路线","射程尺","高难单体HP",
        "原始第1轮","原始第2轮","原始第3轮","累计有效HP1","累计有效HP2","累计有效HP3",
        "累计削血1%","累计削血2%","累计削血3%","击杀率1%","击杀率2%","击杀率3%","第三轮新增削血pp","时限加权削血%","动作资源"],rows)
    print(f"{len(rows)} same-target trajectories")


if __name__=="__main__":main()
