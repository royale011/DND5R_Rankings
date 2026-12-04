"""同一张卡与同一轮上的双重交付，保留分别撤去攻击或被动支援的结果。"""
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from shared import *
from field_trials import career_cards
from alarm import initiative,saves,signature,passive_signature
from mechanics import weapon_roll,ordinary_weapon
from day_damage import plain_attack


@lru_cache(None)
def finish(dice,count,hp):
    states={0:1.}
    for i in range(count):
        nxt=defaultdict(float)
        for old,p in states.items():
            for v,q in dice:nxt[min(hp,old+v)]+=p*float(q)
        states=nxt
    return states.get(hp,0.)


def one(key,levels=None,career_deck=None):
    records=[];physical={}
    for lv in (range(1,21) if levels is None else levels):
        t=tier(lv);hp=(6,12,20,25)[t-1];out=defaultdict(lambda:[0.,0.,0.])
        for weight,options in (career_deck or career_cards)(key,lv):
            sheets=[]
            for c in options:
                p=passive_signature(signature(c),False)
                hits=[]
                for near in (True,False):
                    shape=(c.cls,lv,near,c.stat("dex"),c.stat("str"),c.prime,c.attacks,c.feat_at)
                    if shape not in physical:
                        if c.cls=="Ref":roll,n=plain_attack("Ref",lv,near),1
                        else:roll,n,_=weapon_roll(c,near)
                        chances=[finish(roll,n,hp)]
                        spare=ordinary_weapon(c.cls,lv,near,c.feat_at)
                        if spare:chances.append(finish(spare,1,hp))
                        physical[shape]=max(chances)
                    hits.append(physical[shape])
                sheets.append((hits,p))
            for i,reach in enumerate(("近位","远位")):
                for spread in (False,True):
                    for kind in ("三人先攻","三人豁免","关键一人豁免"):
                        plans=[]
                        for hits,person in sheets:
                            support=initiative(person,spread,True) if kind=="三人先攻" else saves(person,spread,True,kind=="关键一人豁免")
                            plans.append((hits[i]*support,hits[i],support))
                        both,a,b=max(plans)
                        r=out[reach,"分散" if spread else "集中",kind]
                        for j,x in enumerate((a,b,both)):r[j]+=weight*x
        for (reach,geo,kind),v in out.items():records.append([key,lv,t,reach,geo,kind,*v])
    return records


def build():
    with ProcessPoolExecutor(4) as pool:
        records=[r for group in pool.map(one,["Ref",*SUBJECTS],chunksize=2) for r in group]
    write("joint-levels.csv.gz","身份 等级 Tier 距离 站位 协同目标 只计本人击破 只计无动作支援 两项同时完成".split(),records)
    print(len(records),"个同卡双任务与拆除对照")

if __name__=="__main__":build()
