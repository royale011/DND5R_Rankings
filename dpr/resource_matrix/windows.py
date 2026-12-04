"""Two cold-start rounds on the same High target as the burst benchmark."""
from collections import defaultdict
import json
from .engine import SEED, extend, native, node, rough
from .model import CASES, targets
from .scoring import VIEWS, fits


def windows(cls,lv,coarse=768,samples=24576,seed=SEED):
    pools={};jobs=[];index={}
    for side in ("close","ranged"):
        lane=side+"_sustained"
        high=targets()[lv,side+"_burst"]
        all_routes=extend(cls,lv,lane,native(cls,lv,lane),high)
        for group in ("N","A","Xt"):
            eligible=[r for r in all_routes if not r.access.special and fits(r.access,VIEWS[group])]
            keys=defaultdict(int);pool=[]
            for r in sorted(eligible,key=lambda r:rough(r,high),reverse=True):
                key=r.loadout,r.conc,r.reach>=60
                if keys[key]>=3 and "插件" not in r.name and "微元素" not in r.name:continue
                keys[key]+=1
                j=dict(target=high,turns=r.turns[:2],boon=r.boon and lv>=19 and cls!="ValorTurret",salt=lv*27+int(side=="close"),report=True)
                k=json.dumps(j,sort_keys=True,separators=(",",":"))
                if k not in index:index[k]=len(jobs);jobs.append(j)
                pool.append((r,index[k]))
            pools[side,group]=pool
    first=node(jobs,coarse,seed)
    short={k:sorted(pool,key=lambda p:first[p[1]][1],reverse=True)[:6] for k,pool in pools.items()}
    ids=sorted({i for ps in short.values() for _,i in ps})
    fin=dict(zip(ids,node([jobs[i] for i in ids],samples,seed^33441)))
    rows=[]
    for (side,group),ps in short.items():
        if not ps:continue
        r,i=max(ps,key=lambda p:(fin[p[1]][1],fin[p[1]][0]))
        raw,cap,kill,err,r1,r2=fin[i]
        hp=targets()[lv,side+"_burst"]["hp"]
        rows.append([CASES[cls],lv,"近" if side=="close" else "远",group,r.name,hp,
                     r1,r2,raw,cap,100*cap/hp,kill*100,err,r.reach,r.ledger])
    return rows
