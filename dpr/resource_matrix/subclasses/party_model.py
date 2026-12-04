"""Integrate mutually exclusive party support packages before grades are assigned."""
import json
import math
from copy import copy
from ..attribution import actor_job, measured
from collections import defaultdict
from dataclasses import replace
from functools import lru_cache
from itertools import combinations
from ..model import Access, LANES
from ..scoring import Value, states, fits
from ..opportunity import universal
from .team_advantage import with_advantage, support_effect

def party_states(level,lane,variant="base"):
    # One partner can commit early support spells before Haste becomes available.
    if level>=5 or variant=="own_only":return states(level,lane,variant)
    rate=.12 if level<3 else .16
    if variant=="scarce":rate*=.5
    if variant=="rich":rate*=2
    return tuple((replace(s,allies=n),w*share) for s,w in states(level,lane,variant)
                 for n,share in ((0,1-rate),(1,rate)) if share)

def effect_id(method):
    return {"hold":"paralyzed","stun":"stunned","stun_next":"guiding"}.get(method,method)

def _rank_seeds(group,target):
    # Include both the measured leader and options that specifically scale with
    # more hits, automatic failures or close criticals. Screen again per distance.
    out={}
    for distance in (0,.35,1):
        out[id(max(group,key=lambda v:v.score(distance)))]=max(group,key=lambda v:v.score(distance))
    def leverage(v):
        attacks=saves=crit=0.
        for turn in v.route.turns:
            for e in turn:
                pool=sum(n*(s+1)/2 for n,s,*_ in e.get("dice",[]))
                if e["kind"]=="attack" and not e.get("noAdv"):
                    count=e.get("count",1)
                    crit+=count*pool*(not e.get("pet"))
                    if not e.get("edge") or e.get("disadv"):
                        attacks+=count*(pool+e.get("flat",0))
                if e.get("stat") in ("str","dex"):
                    saves+=pool*(1 if not e.get("half") else .5)*e.get("targets",1)
        return (attacks/len(v.route.turns),saves/len(v.route.turns),crit/len(v.route.turns))
    metrics=[(v,leverage(v)) for v in group]
    for i in range(3):
        v,m=max(metrics,key=lambda pair:pair[0].score(.35)+.45*pair[1][i])
        if m[i]:out[id(v)]=v
    return list(out.values())

def mechanisms(level,lane,target,variant="base"):
    from .team_frequency import support_mix
    return support_mix(level,lane,target,variant)

def window_masks(method,level,lane,target,nrounds):
    from .team_frequency import windows
    area=target["count"]>1
    timing=lane.split("_")[0]+("_sustained" if nrounds==3 else "_burst")
    ww=windows(method,level,timing,target)
    ww=ww.items() if isinstance(ww,dict) else ww
    # Hold, stun, guiding, Shining Smite, Wolf and Blinding Smite are
    # audited for a specific target. Multiple targets need separate saves.
    group=area and method in ("faerie","web","entangle")
    size=target["count"] if group else 1
    dist=defaultdict(float)
    for p,rounds in ww:
        if p<=0:continue
        selected=tuple(i for i in rounds if i<nrounds)
        if not selected:continue
        dist[selected]+=p
    if not dist:return ()
    if not group:
        return tuple((p,(0,),rounds) for rounds,p in dist.items())
    stat={"faerie":"dex","entangle":"str","web":"dex"}[method]
    from ..model import primary,proficiency
    dc=8+primary(level)+proficiency(level)
    failure=min(1.,max(0.,(dc-target["saves"][stat]-1)/20))
    if failure<=0:return ()
    # Shared arrival, independent initial saves. Later escapes are integrated
    # by the marginal window profile. Each victim retains its own HP cap.
    active=sum(dist.values())
    arrival=min(1.,active/failure)
    failure=active/arrival
    result=[]
    for rounds,p in dist.items():
        for n in range(1,size+1):
            for mask in combinations(range(size),n):
                result.append((p/failure*(failure**n)*(1-failure)**(size-n),mask,rounds))
    return tuple(result)

def _without_new_save_benefit(before,after):
    """Retain attack advantage and criticals when the extra save leverage is lost."""
    def revert(a,b):
        changed=dict(b)
        for key in ("teamSaveDisadvMask","teamDexDisadvMask","teamAutoFailMask","teamToppleDisadv","teamToppleAutoFail","teamBurnSaveDisadvMask","teamRiderSaveDisadv"):
            if key in a:changed[key]=a[key]
            else:changed.pop(key,None)
        if a.get("link") and b.get("link"):changed["link"]=revert(a["link"],b["link"])
        return changed
    turns=[[revert(a,b) for a,b in zip(old,new)] for old,new in zip(before.turns,after.turns)]
    return after.variant(turns=turns) if turns!=before.turns else None


class PartyChoices:
    def __init__(self,cls,level,lane,target,values,sampler,samples,seed,credit,counter=None):
        self.level,self.lane,self.target=level,lane,target
        self.credit=credit;self.tables={};self.results={};self.mixes={}
        mix=mechanisms(level,lane,target)
        groups=defaultdict(list)
        for v,_ in values:
            r=v.route
            if r.access.allies>=2 or r.access.special>=2 or universal(r) or r.portable_area:continue
            groups[(r.access,r.reach>=60,r.occupied,r.deploy)].append(v)
        seeds=[v for g in groups.values() for v in _rank_seeds(g,target)]
        jobs=[];ids={}; records=[]; memo={}; calendar={}
        from .team_frequency import target_population
        population=target_population(target)
        # Sensitivity to spending an available Legendary Resistance on a
        # damaging save after control lands. This discounts only the incremental
        # saving-throw effect; the status and attack advantages remain active.
        lr_share=sum(p for p,(_,_,_,lr,_) in population if lr)
        lr_spend=lr_share*(.35 if lane.endswith("burst") else .15)
        def transformed(v,method,mask,rounds,resist=False):
            if v is None:return None
            rounds=tuple(i for i in rounds if i<len(v.route.turns))
            if not rounds:return None
            mech=effect_id(method)
            if mech in ("paralyzed","stunned","unconscious"):
                # Auto-crits only within 5 ft, not a whole 10-15 ft aura or
                # a distant pet. Mark unknown per-attack geometry conservatively.
                rs=v.route
                if lane.startswith("ranged") or rs.reach>5:
                    rs=rs.variant(turns=[[dict(e,withinFive=False) if e["kind"]=="attack" and "withinFive" not in e else e
                                          for e in tr] for tr in rs.turns])
            else:rs=v.route
            key=(id(v),mech,mask,rounds,resist)
            if key not in memo:
                r=with_advantage(rs,lane,mech,target["count"],affected_targets=mask,active_rounds=rounds)
                if r is not None and resist:r=_without_new_save_benefit(rs,r)
                if r is None:
                    memo[key]=None
                else:
                    job=dict(target=target,turns=r.turns,boon=level>=19 and cls!="ValorTurret" and r.boon,
                             luck="幸运一击" in r.name,salt=level*23+LANES.index(lane))
                    actor_job(job)
                    sid=json.dumps(job,sort_keys=True,separators=(",",":"))
                    if sid not in ids:ids[sid]=len(jobs);jobs.append(job)
                    memo[key]=(r,ids[sid])
            return memo[key]
        for method,fraction in mix.items():
            if not fraction or method=="conventional":continue
            for v in seeds:
                nr=len(v.route.turns)
                key=(method,nr)
                if key not in calendar:
                    kinds=(method,"stun_next") if method=="stun" else (method,)
                    calendar[key]=[(kind,p,mask,window) for kind in kinds for p,mask,window in
                                   window_masks(kind,level,lane,target,nr)]
                shapes=calendar[key]
                packed=defaultdict(float); identifiers={}
                for kind,p,mask,window in shapes:
                    split=lr_spend if kind in ("grave","hold","stun","web","entangle") else 0.
                    for resist,pr in ((False,1-split),(True,split)):
                        if pr<=0:continue
                        front=transformed(v,kind,mask,window,resist)
                        back=transformed(v.fallback,kind,mask,window,resist)
                        cost=counter.key(kind,mask,window,resist,v.route) if counter else None
                        if front is None and back is None and cost is None:continue
                        signature=(None if front is None else front[1],None if back is None else back[1],cost)
                        packed[signature]+=p*pr;identifiers[signature]=(front,back,cost)
                if packed:records.append((method,v,[(p,*identifiers[k]) for k,p in packed.items()]))
        # Smaller random sample for a conditional contribution with a low
        # population share. The upper-bound verification increases it independently.
        self.samples=min(samples,max(1024,samples//4))
        draws=sampler(jobs,self.samples,seed) if jobs else []
        self.policies=defaultdict(list)
        for method,v,paths in records:
            outcomes=[]
            # Use signed differences from the paired off plan. This permits a
            # multi-target effect with a common arrival and independent saves.
            for p,front,back,cost in paths:
                if front:val=measured(front[0],draws[front[1]])
                else:val=copy(v)
                val.fallback=measured(back[0],draws[back[1]]) if back else v.fallback
                outcomes.append((p,val,cost))
            req=replace(v.route.access,allies=v.route.access.allies+1)
            self.policies[method].append((req,v,outcomes))

    def best(self, method, state, dist, gate, personal, baseline, scope):
        # Each candidate is a (total HP, unit HP) pair. Always select by total.
        # The ownership column follows that same policy, including failures.
        scoped=getattr(self.credit,"scope_key",None)
        pricing={"scope":scope} if scoped else {}
        key=(method,dist,gate,personal,scoped(scope)) if scoped else (method,dist,gate,personal)
        if key not in self.tables:
            opts={}
            for req,v,outcomes in self.policies.get(method,()):
                old=self.credit(v,dist,gate,personal,**pricing)
                branches=[(p,self.credit(result,dist,gate,personal,comparison=cost,**pricing))
                          for p,result,cost in outcomes]
                total=old[0]+math.fsum(p*(x[0]-old[0]) for p,x in branches)
                unit=old[1]+math.fsum(p*(x[1]-old[1]) for p,x in branches)
                tag=(req,v.route.deploy)
                if tag not in opts or total>opts[tag][0]:
                    opts[tag]=(total,min(max(0.,total),max(0.,unit)))
            self.tables[key]=opts
        cache=(method,state,dist,gate,personal,scope)
        if cache not in self.results:
            from .deployment import allowed
            self.results[cache]=max((val for (req,tag),val in self.tables[key].items()
                                     if fits(req,state) and allowed(tag,scope)),
                                    key=lambda x:x[0],default=(0.,0.))
        result=self.results[cache]
        return result if result[0]>baseline[0] else baseline

    def value(self,s,dist,gate,personal,regular,scope,variant="base"):
        if not s.allies:return regular(s,dist,gate,personal)
        key=(s,dist,gate,personal,scope,variant)
        if key in self.results:return self.results[key]
        before=regular(s,dist,gate,personal)
        reserved=regular(replace(s,allies=s.allies-1),dist,gate,personal)
        if variant not in self.mixes:self.mixes[variant]=mechanisms(self.level,self.lane,self.target,variant)
        mix=self.mixes[variant]
        choices=[(p,before if m=="conventional" else
                  self.best(m,s,dist,gate,personal,reserved,scope)) for m,p in mix.items() if p]
        result=tuple(math.fsum(p*v[idx] for p,v in choices) for idx in (0,1))
        self.results[key]=result
        return result
