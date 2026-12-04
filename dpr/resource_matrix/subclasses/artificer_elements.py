"""EFA creature-item career. Commit the inventory before either encounter is revealed."""
from collections import defaultdict
from fractions import Fraction
from functools import lru_cache
from itertools import product
from math import fsum
from ..model import Access, Route, attack, auto, dice, save, targets
from ..engine import rough

CAREER="elements"
LABEL="仿制元素宝石／器具"
SHARE=1/6
# Project assumptions, in minutes; every activation takes its own six-second action.
# A 90-minute separation cannot be rescued by rolling the second encounter's warning.
CLOCKS={"scarce":((.75,.20,.05),.20,.60),"base":((.50,.30,.20),.50,.80),
        "rich":((.20,.35,.45),.80,.95)}
WARNING=(0,1,8)
FORMS={"气":("Air Elemental",8,2,8,5),"水":("Water Elemental",7,2,8,4),
       "火":("Fire Elemental",6,2,6,3),"土":("Earth Elemental",8,2,8,5)}


@lru_cache(None)
def inventory(level,vessel="火",armor=False):
    gems=list("气水火土"[:max(0,min(4,level-8))]) if level>=10 else []
    if not gems:return ()
    records=[(g,"宝石") for g in gems]
    if level>=14:records.append((vessel,"器具"))
    if level>=18:records.append(({"火":"气","水":"土","土":"火","气":"水"}[vessel],"器具"))
    if level in (10,11) or level>=14 or armor and level in (12,13):records.append(("气","转变"))
    return tuple(records)


def actions(items):
    steps=[]
    for g,kind in items:
        if kind=="转变":steps.append("")  # transform another still-magical object
        # The stone alone may place the creature up to 30 feet from its user.
        steps.append("岩" if g=="土" and kind=="器具" else g)
    return tuple(steps)


TIMING={(wave,lead,carry):f"element_{wave}_{lead}_{int(carry)}"
        for wave in (1,2) for lead in WARNING for carry in ((False,) if wave==1 else (False,True))}
TIMING_NAMES={tag:f"第{wave}场／预备{lead}动作／"+("首场元素仍在" if carry else "无上场元素")
              for (wave,lead,carry),tag in TIMING.items()}


def timing_weights(climate):
    warning,close,survival=CLOCKS.get(climate,CLOCKS["base"])
    out={}
    for (wave,lead,carry),tag in TIMING.items():
        live=close*survival
        p=1. if wave==1 else live if carry else 1-live
        out[frozenset((tag,))]=.5*warning[WARNING.index(lead)]*p
    return out


def timeline(level,vessel,wave,lead,carry,armor=False):
    items=inventory(level,vessel,armor);split=(len(items)+1)//2
    first=actions(items[:split]);late=actions(items[split:])
    steps=first if wave==1 else late
    active=[k for k in first if k] if carry else []
    active.extend(g for g in steps[:lead] if g)
    answer=[]
    for i in range(3):
        j=i+lead
        if j<len(steps) and steps[j]:active.append(steps[j])
        answer.append((j<len(steps),tuple(active)))
    return tuple(answer)


@lru_cache(None)
def schedules(level,climate="base",vessel="火"):
    """Three score turns in a randomly sampled encounter of a jointly affordable day.
    At most one owner action per turn. No access to tomorrow's preparation."""
    items=inventory(level,vessel)
    split=(len(items)+1)//2
    first,second=actions(items[:split]),actions(items[split:])
    w,close,survive=CLOCKS[climate]
    outcomes=defaultdict(Fraction)
    for number,steps in enumerate((first,second)):
        # Only the first allocation can carry; all of its objects are activated
        # by the end of fight one (at most 4 startup actions; the last can follow
        # the three scoring turns). The campaign has at least 20 minutes between starts.
        old=tuple(g for g in first if g)
        carries=[((),1.)] if not number else [(old,close*survive),((),1-close*survive)]
        for lead,notice in zip(WARNING,w):
            for carried,available in carries:
                active=list(carried)+[g for g in steps[:lead] if g]
                remainder=steps[lead:];scene=[]
                for i in range(3):
                    pay=i<len(remainder)
                    if pay and remainder[i]:active.append(remainder[i])
                    scene.append((pay,tuple(active)))
                outcomes[tuple(scene)]+=Fraction(str(notice))*Fraction(str(available))/2
    total=sum(outcomes.values())
    if abs(float(total)-1)>1e-12:raise ValueError("two-encounter shares")
    return tuple((float(p/total),scene) for scene,p in outcomes.items())


def eligible(r):
    # The actual known plans and simultaneous item slots are all committed. SSI
    # and Homunculus Servant are independent class/spell resources, not replicas.
    paid=("自制加速","自制魔杖","自制飞弹","自制元素","火球珠","复制火球项链","自制焰舌","仿制+","仿制＋","自制+","自制＋")
    if r.loadout=="自制加速" or any(x in r.name+" "+r.ledger for x in paid):return False
    # The enchanted weapon of the battle smith isn't supplied by an unspent plan.
    if ("战地匠师" in r.name or "魔法武器双攻" in r.name) and "自制" in r.ledger:return False
    return all(tag.startswith(("sim_", "simulacrum")) for tag in r.deploy.split("+") if tag) and not r.conditions and not r.portable_area


def blows(kind,level,lane,distance,age):
    """Per-body distance from the owner at activation. Ground targets are clustered.
    All after-owner actions disappear from the strict owner-turn burst."""
    if lane.endswith("burst"):return []
    if kind=="岩":kind="土";distance=max(5,distance-30)
    area=lane.endswith("aoe");n=targets()[level,lane]["count"] if area else 1
    who,bonus,num,face,flat=FORMS[kind]
    def tagged(e):return dict(e,pet=True,deployedActor=True,replicaElement=kind)
    if kind=="土" and distance>40 and age==0:
        return [tagged(attack(dice(1,6),5,8,count=2))]
    reach={"气":100,"水":35,"火":55,"土":40}[kind]
    arrived=distance<=reach or age>0
    if kind=="水" and area and ((age==0 and distance<=30) or (age==1 and distance>30)):
        return [tagged(save(dice(4,8),15,"str",flat=4,targets=min(n,2)))]
    out=[tagged(attack(dice(num,face),flat,bonus,count=2))] if arrived else []
    if kind=="火":
        # Entry damage once per enemy on this elemental's turn. Ten-foot aura
        # at turn end does not require an attack. Burning is one hazard per victim.
        for j in range(n):
            if age>0 or distance+5*j<=50:
                out.append(tagged(dict(auto(dice(1,10)),target=j,ringFree=area)))
            if age>0 or distance+5*j<=60:
                out.append(tagged(dict(auto(dice(1,10)),target=j,ringFree=area)))
    return out


def cold_other(row,r):
    # Only an already-independent creature or an explicit bonus-action command
    # can still function while the owner is using the object. First-turn spell
    # summons and an unbuilt cannon must never be left behind as a free action.
    permanent=("钢铁守卫" in r.name or "凶猛伙伴" in r.name)
    servant="仆从" in r.name and ("储法" in r.name or "人工生命" in r.name)
    return [e for e in row if (e.get("simulacrumActor") or permanent and e.get("classCompanion") or
            servant and e.get("pet") and not e.get("classCompanion"))]


def sample_route(r,level,lane,far,window,armor=False):
    dist=5 if lane.startswith("close") else 60 if far else 20
    n=len(r.turns);n_targets=targets()[level,lane]["count"]
    events=[[] for _ in range(n)];occupation=0.;unit_cost=0.
    vessels=(("火",.4),("水",.2),("土",.2),("气",.2)) if level>=14 else (("火",1.),)
    windows=((1.,window),) if window else ((.5,(1,0,False)),(.5,(2,0,False)))
    grouped=defaultdict(float)
    for vessel,p in vessels:
        for q,which in windows:grouped[timeline(level,vessel,*which,armor=armor)]+=p*q
    variants=[(p,scene) for scene,p in grouped.items()]
    weights=tuple(p for p,_ in variants)
    for face,(_,scene) in enumerate(variants):
        start_age={}
        owner_step=0
        for i,(pay,bodies) in enumerate(scene[:n]):
            if not pay:
                row=list(r.turns[min(owner_step,n-1)]);owner_step+=1
            else:row=cold_other(r.turns[min(owner_step,n-1)],r)
            occupation+=weights[face]*(1 if pay else r.occupied)/n
            # The caster's spell/action itinerary starts only when startup has
            # finished; later dependent attacks never survive a dropped cast.
            for j,g in enumerate(bodies):
                if j not in start_age:start_age[j]=i
                body=blows(g,level,lane,dist,i-start_age[j])
                row+=body
                if lane.endswith("aoe") and body:
                    _,bonus,num,die,flat=FORMS["土" if g=="岩" else g]
                    if g=="土" and dist>40 and i==start_age[j]:num,die=1,6
                    if any(e["kind"]!="auto" for e in body):
                        h=min(.95,max(.05,(21+bonus-targets()[level,lane]["ac"])/20))
                        unit_cost+=weights[face]*2*(h*(num*(die+1)/2+flat)+.05*num*(die+1)/2)/n
            if i and not lane.endswith("aoe") and any(g=="火" for g in scene[i-1][1]):
                row.append(dict(auto(dice(1,4)),pet=True,deployedActor=True,replicaElement="火",triggerChance=.5))
            if lane.endswith("aoe"):
                hits={e.get("target",0) for e in row}
                if len(hits)<2 and not any(e.get("targets",1)>1 or e.get("orbDice") for e in row):row=[]
                else:
                    cursor=0;assigned=[]
                    for e in row:
                        if e.get("replicaElement") and e["kind"]=="attack":
                            for _ in range(e.get("count",1)):
                                assigned.append(dict(e,count=1,target=cursor%n_targets))
                                cursor+=1
                        else:assigned.append(e)
                    row=assigned
            events[i].extend(dict(e,replicaFace=face,replicaWeights=weights) for e in row)
    marker="" if lane.startswith("close") else ("［长投］" if far else "［近投］")
    return r.variant(name="元素两战／"+r.name+marker,turns=events,reach=5 if dist==5 else dist,
        ledger="固定元素方案分留两战；0／1／8个预备动作，间隔20或90分钟，离首次启用满一小时即消失。本人启动时不施原法。"+r.ledger,
        loadout="元素方案／"+r.loadout,occupied=occupation,portable_area=False,
        unit_opportunity=unit_cost if lane.endswith("aoe") else None,
        deploy="+".join(sorted(filter(None,(r.deploy,TIMING[window] if window else "")))))


def portfolios(level,ports,spec=None):
    armor=bool(spec and spec.short=="Armorer")
    out={}
    for lane,rs in ports.items():
        from dataclasses import replace
        clean=[r.variant(access=replace(r.access,gear=max(1,r.access.gear))) if "智力魔法" in r.name else r
               for r in rs if eligible(r)]
        if lane.endswith("burst"):
            out[lane]=clean;continue
        # Keep all legal ordinary alternatives in the committed career. Only
        # equivalent owner rotations are shortlisted for the combined schedule.
        out[lane]=list(clean);groups=defaultdict(list);target=targets()[level,lane]
        for r in clean:
            if r.access.gear or r.access.allies or r.access.special or r.loadout in ("形态","独立物品","法术学徒","龙裔"):continue
            groups[(r.access.spend,r.access.build,r.reach>=60,r.deploy)].append(r)
        seeds=[max(pool,key=lambda r:rough(r,target)) for pool in groups.values()]
        blank=Route("主人只部署",([[] for _ in range(3)] if lane.endswith("sustained") else [[]]),
                    reach=5 if lane.startswith("close") else 120,occupied=0,boon=False)
        for r in [blank,*seeds]:
            for case in TIMING:
                out[lane].append(sample_route(r,level,lane,False,case,armor))
                if lane.startswith("ranged"):
                    distant=r if r.reach>=60 else blank
                    other=sample_route(distant,level,lane,True,case,armor)
                    out[lane].append(other.variant(name="元素两战／"+r.name+"［长投］"))
    return out


def sample_jobs(jobs,samples,seed,sampler):
    """Marginalize the day once per fight, never independently per event."""
    physical=[];offsets=[]
    for job in jobs:
        tagged=next((e for tr in job["turns"] for e in tr if "replicaFace" in e),None)
        if tagged is None:
            offsets.append([(1.,len(physical))]);physical.append(job);continue
        parts=[]
        for face,p in enumerate(tagged["replicaWeights"]):
            turns=[[{k:v for k,v in e.items() if k not in ("replicaFace","replicaWeights","replicaElement")}
                    for e in tr if e.get("replicaFace",face)==face] for tr in job["turns"]]
            parts.append((p,len(physical)));physical.append(dict(job,turns=turns))
        offsets.append(parts)
    results=sampler(physical,samples,seed)
    return [[fsum(p*results[i][j] for p,i in parts) for j in range(len(results[parts[0][1]]))] for parts in offsets]
