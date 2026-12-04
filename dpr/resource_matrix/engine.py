"""Generate legal routes, screen them and integrate the opportunity scenarios."""
import json
import math
import subprocess
from collections import defaultdict
from dataclasses import astuple, replace
from pathlib import Path

from .model import (Access, LANES, Route, attack, cantrip, dice,
                    primary, proficiency, repeated, targets, tier)
from .martial import style_family, weapon_routes
from .spells import spell_routes
from .continuity import previous_routes
from .resources import assistance, equipment_routes
from .special import special_routes
from .holdouts import knight, turret
from .opportunity import action_costs, alternatives, deployment, exchange, independent_owner, requirement, universal
from .scoring import VIEWS, fits, order, states
from .attribution import actor_job, measured

SEED=7313621


def native(cls,lv,lane):
    if cls=="EldritchKnight":
        return native("Fighter",lv,lane)+(spell_routes(cls,lv,lane)+knight(lv,lane) if lv>=3 else [])
    if cls=="ValorTurret":
        routes=turret(lv,lane)+spell_routes(cls,lv,lane)+special_routes(cls,lv,lane)
    else:
        routes=weapon_routes(cls,lv,lane)+spell_routes(cls,lv,lane)+previous_routes(cls,lv,lane)+special_routes(cls,lv,lane)
        from .drops import martial as drop_martial
        routes+=drop_martial(cls,lv,lane,routes)
    # At least a mundane close or distant single attack legitimately exists.
    # The basic bow is also available as the same-build 60-foot fallback.
    if not lane.endswith("aoe"):
        close=lane.startswith("close")
        phys=primary(lv) if cls in ("Monk","Rogue","Fighter","Ranger") else 2
        attacks=1+int(lv>=5 and cls in ("Monk","Fighter","Ranger","Barbarian","Paladin"))+int(cls=="Fighter" and lv>=11)+int(cls=="Fighter" and lv==20)
        # A non-archer Fighter/Ranger, Monk or Rogue can use its own DEX;
        # other profiles assume Dex 14 only. This is a guaranteed secondary arm.
        if close:phys=primary(lv) if cls in ("Fighter","Ranger","Barbarian","Monk","Paladin","Rogue") else 2
        damage=dice(1,6)
        if cls=="Paladin" and close and lv>=11:
            damage+=dice(1,8)
        e=attack(damage,phys,phys+proficiency(lv),count=attacks,weapon="main")
        turns=repeated([e]) if lane.endswith("sustained") else [[e]]
        routes.append(Route("常备轻武器" if close else "随身短弓",turns,reach=5 if close else 80,loadout="基本武器",
                            ledger="基础熟练武器，无额外专长，无外部附魔或队友。"))
    if cls=="Rogue" and lv==20 and not lane.endswith("sustained") and not lane.endswith("aoe"):
        routes += [r.variant(name=r.name+"·幸运一击",access=replace(r.access,spend=1),
                             ledger=r.ledger+" 一次短休幸运一击，失败改20。") for r in routes if r.loadout!="基本武器"]
    return routes


def rough(route,target):
    """Order extensions of similar rotations before the stochastic comparison."""
    def average(pool):return sum(n*(sum(max(i,m) for i in range(1,s+1))/s) for n,s,*rest in pool for m in [rest[0] if rest else 1])
    total=0
    for turn in route.turns:
        for e in turn:
            base=average(e.get("dice",[]))
            multiplier=e.get("damageMultiplier",1)
            if e.get("tableKey") in ("圣武士两战资源","闪电之环两场"):
                multiplier/=e["tableSides"]
            if e["kind"]=="attack":
                h=max(.05,min(.95,(21+e["bonus"]-target["ac"])/20))
                if e.get("edge"):h=1-(1-h)**(3 if e.get("elf") else 2)
                total+=multiplier*((h*(base+e["flat"])+.05*base)*e.get("count",1)+average(e.get("first",[]))*h)
            elif e["kind"]=="auto":total+=multiplier*(base+e.get("flat",0))
            else:
                fail=max(0,min(1,(e["dc"]-target["saves"][e["stat"]]-1)/20))
                total+=multiplier*(base+e.get("flat",0))*(fail+(1-fail)*.5*e["half"])*e.get("targets",1)
    return total/len(route.turns)


def extend(cls,lv,lane,base,target):
    from dpr.area_routing import alternative_group
    # Retain all native routes. Branch items/support on representatives of each
    # engine, spend class, reach, concentration and weapon/attack density.
    def grouping(r):
        attacks=sum(e.get("count",1)/e["tableSides"] if e.get("tableKey")=="闪电之环两场" else e.get("count",1)
                    for turn in r.turns for e in turn if e.get("weapon")=="main")
        group=alternative_group((r.loadout,r.access,r.deploy,r.conc,r.reach>=60,min(5,attacks),"幸运一击" in r.name),r)
        if cls in ("Barbarian","Fighter","EldritchKnight","Paladin","Ranger") and (style:=style_family(r)):
            # A single enchantment belongs to one weapon. Two itineraries with
            # different main/off-hand opportunities may prefer different items.
            counts=defaultdict(float)
            for turn in r.turns:
                for e in turn:
                    if e.get("kind")!="attack" or e.get("weapon") not in ("main","off") or e.get("pet"):continue
                    weight=1/e["tableSides"] if e.get("tableKey") in ("圣武士两战资源","闪电之环两场") else 1
                    obj=e.get("weaponObject",e["weapon"])
                    if str(obj).startswith("throw:"):obj="throw"
                    counts[obj]+=weight*e.get("count",1)
            return (*group,style,tuple(sorted(counts.items())))
        return group
    pools=defaultdict(list)
    for r in base:
        if not r.access.gear:pools[grouping(r)].append(r)
    seeds=[r for rows in pools.values() for r in sorted(rows,key=lambda x:rough(x,target),reverse=True)[:2]]
    chassis="Fighter" if cls=="EldritchKnight" else cls
    items=equipment_routes(chassis,lv,lane,seeds)
    # Class items add to this caster's own spell DC, never to an ally or a
    # reproduced object's fixed DC. Choose a single focus and no weapon bonus.
    if cls not in ("Fighter","EldritchKnight","Barbarian","Monk","Rogue") and not (cls=="ValorTurret" and lv<4):
        for r in base:
            if r.access.gear or r.access.build or r.loadout!="施法":continue
            f=min(3,tier(lv))
            seq=[[dict(e,dc=e["dc"]+f) if e["kind"]=="save" and not (e.get("pet") or e.get("deployedActor") or e.get("selfForm") or e.get("ownerForm")) else e for e in tr] for tr in r.turns]
            if seq!=r.turns:
                items.append(r.variant(name=r.name+f"／职业法器+{f}",turns=seq,access=replace(r.access,gear=1),
                    ledger=r.ledger+" 单件相应职业法器只提高本人施法豁免DC。"))
    for r in base+items:
        if not r.access.gear or r.access.allies:continue
        pools[grouping(r)].append(r)
    support_seeds=[r for rows in pools.values() for r in sorted(rows,key=lambda x:rough(x,target),reverse=True)[:2]]
    allies=[new for r in support_seeds for new in assistance(chassis,lv,lane,r)]
    return base+items+allies


def node(jobs,samples,seed):
    if not jobs:return []
    args=["node",str(Path(__file__).with_name("simulate.mjs"))]
    run=subprocess.run(args,input=json.dumps(dict(trials=samples,seed=seed,jobs=jobs),separators=(",",":")),
                       encoding="utf-8",stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    if run.returncode:raise RuntimeError(run.stderr)
    out=json.loads(run.stdout)
    assert len(out)==len(jobs)
    return out


def route_job(cls, level, lane, route, target):
    """The same damage inputs and random stream for a portfolio and a paired weapon comparison."""
    return actor_job(dict(target=target,turns=route.turns,boon=level>=19 and cls!="ValorTurret" and route.boon,
                          luck="幸运一击" in route.name,salt=level*23+LANES.index(lane)))


def solve_class_level(cls,lv,coarse,final,seed=SEED,*,portfolios=None,simulation=node,lanes=LANES,party=False,deployments=None):
    from dpr.area_routing import optional_action_credit, with_free_area
    original_sampler=simulation
    def simulation(work,samples,salt):
        return with_free_area(work,samples,salt,original_sampler)
    table={}
    jobs=[]
    jobids={}
    by_lane={}
    opportunity_jobs={}
    def own(lane):
        return portfolios[lane] if portfolios is not None else native(cls,lv,lane)
    for lane in lanes:
        k=LANES.index(lane)
        target=targets()[lv,lane]
        base=own(lane)
        routes=extend(cls,lv,lane,base,target)
        if portfolios is not None:
            from .subclasses.actor_origins import mark_origins
            routes=mark_origins(cls,lv,lane,routes)
        nr=3 if lane.endswith("sustained") else 1
        empty=Route("无有效路线",[[] for _ in range(nr)],reach=5 if lane.startswith("close") else 120,
                    ledger="已检索的候选在该情形没有可用伤害。",loadout="无")
        routes=[empty,*routes]
        pairs=[]
        seen=set()
        for r in routes:
            assert len(r.turns)==nr or lane.endswith("aoe"),(cls,lv,lane,r.name)
            if not lane.startswith("close") and r.reach<=15:raise ValueError(r)
            job=route_job(cls,lv,lane,r,target)
            key=json.dumps(job,sort_keys=True,separators=(",",":"))
            if key not in jobids:jobids[key]=len(jobs);jobs.append(job)
            idx=jobids[key]
            # The same physical far roll can back several differently named
            # near rotations. Its dice job is shared; the pair identity is not.
            alias=r.name if "［长投］" in r.name or "［近投］" in r.name else ""
            signature=(idx,r.access,r.reach,r.loadout,r.occupied,r.portable_area,r.deploy,r.unit_opportunity,alias)
            if signature in seen:continue
            seen.add(signature);pairs.append((r,idx))
        by_lane[lane]=pairs
        if lane.endswith("aoe"):
            solo=lane.replace("aoe","burst")
            compare=alternatives("Fighter" if cls=="EldritchKnight" else cls,lv,lane,[r for r in own(solo) if independent_owner(r)])
            if cls=="EldritchKnight":
                compare += [(alt.variant(name=f"同目标{n}击",turns=[alt.turns[0]*n]),key)
                            for alt,one in compare if one is True for n,key in ((2,"两击"),(3,"三击"))]
            opportunity_jobs[lane]=[]
            for alt,one in compare:
                job=dict(target=dict(target,count=1),turns=alt.turns,boon=lv>=19 and cls!="ValorTurret" and alt.boon,salt=lv*23+k)
                key=json.dumps(job,sort_keys=True,separators=(",",":"))
                if key not in jobids:jobids[key]=len(jobs);jobs.append(job)
                opportunity_jobs[lane].append((alt,one,jobids[key]))
    coarse_values=simulation(jobs,coarse,seed)
    def attach(lane,measure):
        pairs=by_lane[lane]
        vals=[(measured(r,measure[i]),i) for r,i in pairs if i in measure]
        if lane.startswith("ranged"):
            fallback=next((v for v,_ in vals if v.route.name=="随身短弓"),vals[0][0])
            long_throws={(v.route.name.replace("［长投］","［近投］"),v.route.access,v.route.loadout,v.route.deploy):v
                         for v,_ in vals if "［长投］" in v.route.name}
            for v,_ in vals:
                if v.route.reach<60:
                    v.fallback=long_throws.get((v.route.name,v.route.access,v.route.loadout,v.route.deploy),fallback)
        return vals
    prelim=dict(enumerate(coarse_values));keep=set()
    for lane in lanes:
        vals=attach(lane,prelim)
        pools=defaultdict(list)
        for v,i in vals:
            pools[v.route.access,v.route.deploy,universal(v.route),exchange(v.route)].append((v,i))
            if lane.endswith("aoe"):keep.add(i)
            if v.route.name in ("无有效路线","随身短弓"):keep.add(i)
        # A route dominated within its own access group cannot become preferable
        # merely because another group's resources become available. Retain the
        # near-ties and both distance endpoints before independent resimulation.
        for group in pools.values():
            for distance in (0,.35,1) if lane.startswith("ranged") else (0,):
                sorted_g=sorted(group,key=lambda e:order(e[0],distance),reverse=True)
                best=sorted_g[0][0]
                keep.update(i for v,i in sorted_g if best.score(distance)-v.score(distance)<=
                            max(.025,3.5*(v.se+best.se)))
                keep.add(sorted_g[0][1])
    for lane,pairs in by_lane.items():
        if not lane.startswith("ranged"):continue
        paired={(r.name.replace("［长投］","［近投］"),r.access,r.loadout,r.deploy):i
                for r,i in pairs if "［长投］" in r.name}
        keep.update(paired[key] for r,i in pairs if i in keep and "［近投］" in r.name
                    for key in [(r.name,r.access,r.loadout,r.deploy)] if key in paired)
    for alts in opportunity_jobs.values():keep.update(i for _,_,i in alts)
    ids=sorted(keep)
    high=dict(zip(ids,simulation([jobs[i] for i in ids],final,seed^142173)))
    for lane in lanes:
        target=targets()[lv,lane]
        vals=attach(lane,high)
        opps=opportunity_jobs.get(lane,[])
        opp_tags=frozenset(t for alt,_,_ in opps for t in requirement(alt).split("+") if t)
        def scope_key(scope):return frozenset(scope)&opp_tags
        alternatives_by_distance=action_costs(opps,high,frozenset())
        cost_tables={frozenset():alternatives_by_distance}
        def scope_costs(scope):
            key=scope_key(scope)
            if key not in cost_tables:cost_tables[key]=action_costs(opps,high,key)
            return cost_tables[key]
        counter=None
        if party and lane.endswith("aoe"):
            from .subclasses.team_opportunity import TeamOpportunity
            from .subclasses.party_model import mechanisms
            counter=TeamOpportunity(cls,lv,lane,target,opportunity_jobs[lane],high,alternatives_by_distance,
                                    simulation,final,seed^142173,mechanisms(lv,lane,target))
        def credit(v,dist,gated=True,personal=False,comparison=None,scope=frozenset()):
            if universal(v.route) or (v.route.portable_area and not personal):return (0.,0.)
            if not gated or not lane.endswith("aoe"):return (v.score(dist),v.unit_mix(dist))
            costs=counter.table(comparison,scope) if comparison is not None else scope_costs(scope)
            def deployed(value,h):
                d,unit=value.hp,value.unit_hp
                r=value.route if v.free_hp is not None or value.free_hp is not None else v.route
                cost=exchange(r)
                c=costs[h,(cost if cost in ("两击","三击") else cost=="单击")][0]*r.occupied
                if value.free_hp is not None:
                    return optional_action_credit(d,unit,value.free_hp,value.free_unit_hp,c,r.unit_opportunity)
                if r.unit_opportunity is not None:
                    # The second actor keeps its action even if the owner chooses
                    # a different single-target action against a member of the group.
                    kept=unit*deployment(unit,r.unit_opportunity)
                    own=max(0.,d-unit)
                    return own*deployment(own,c)+kept,kept
                if cost in ("仆从动作","主仆各一动作"):
                    from .model import slots
                    hit=max(.05,min(.95,(21+proficiency(lv)+primary(lv)-target["ac"])/20))
                    pet_cost=hit*(3.5+max(slots("Artificer",lv)))+.05*3.5
                    c=costs.get((h,"仆从"),(pet_cost,""))[0]+(c if cost=="主仆各一动作" else 0)
                if cost=="命中后附赠":
                    # The triggering arrow was going to be fired anyway. Compare
                    # the remaining group damage with the first-turn value of marking.
                    shot=costs[h,True][0]
                    mark=3.5 if lv<20 else 5.5
                    q=deployment(max(0,d-shot),costs.get((h,"印记"),(mark*(1+int(lv>=5)),""))[0])
                    return d*q,unit*q
                q=deployment(d,c)
                if r.name.startswith("勇气额外攻击·一换酸液") and not personal:
                    q=max(0,q-deployment(d,costs[h,False][0]))
                return d*q,unit*q
            at20=deployed(v,0)
            if not lane.startswith("ranged"):return at20
            far=v.fallback or v
            at60=deployed(far,60)
            return tuple((1-dist)*a+dist*b for a,b in zip(at20,at60))

        if opp_tags:credit.scope_key=scope_key
        if party:
            from .subclasses.party_model import PartyChoices, party_states as lattice
            support=PartyChoices(cls,lv,lane,target,vals,simulation,final,seed^142173,credit,counter)
        else:
            lattice=states
        from .subclasses.deployment import allowed, combine_scopes, relevant_scopes
        full_vals=vals
        pref={}
        best_raw={};best_credit={}
        def score_scope(scope):
            vals=[entry for entry in full_vals if allowed(entry[0].route.deploy,scope)]
            def choose(state,dist):
                key=(state,dist,scope)
                if key not in pref:
                    if dist not in best_raw:
                        options={}
                        for v,_ in full_vals:
                            req=(v.route.access,v.route.deploy)
                            if req not in options or order(v,dist)>order(options[req],dist):options[req]=v
                        best_raw[dist]=options
                    pref[key]=max((v for (req,tag),v in best_raw[dist].items() if allowed(tag,scope) and fits(req,state)),key=lambda v:order(v,dist))
                return pref[key]
            size=target["hp"]*target["count"]
            def summary(v,dist):
                return dict(raw=v.raw_mix(dist),damage=v.score(dist),unitRaw=v.unit_mix(dist,raw=True),unitDamage=v.unit_mix(dist),pct=100*v.score(dist)/size,
                            at20=v.hp*100/size,raw20=v.raw,kill20=v.kill,se20=v.se,
                            route=v.route.name,reach=v.route.reach,ledger=v.route.ledger,
                            fallback=(v.fallback.route.name if v.fallback is not None else ""),
                            flat60=(v.fallback.hp if v.fallback is not None else v.hp)*100/size)
            def regular(s,dist,gate=True,personal=False):
                key=(s,dist,gate,personal,scope)
                if key not in pref:
                    mode=(dist,gate,personal,scope_key(scope)) if opp_tags else (dist,gate,personal)
                    if mode not in best_credit:
                        options={}
                        for v,_ in full_vals:
                            req=(v.route.access,v.route.deploy)
                            val=credit(v,dist,gate,personal,scope=scope)
                            if req not in options or val[0]>options[req][0]:options[req]=val
                        best_credit[mode]=options
                    pref[key]=max((value for (req,tag),value in best_credit[mode].items() if allowed(tag,scope) and fits(req,s)),key=lambda x:x[0],default=(0.,0.))
                return pref[key]
            def pair(s,dist,gate=True,personal=False,variant="base"):
                if party:return support.value(s,dist,gate,personal,regular,scope,variant if variant in ("scarce","rich") else "base")
                return regular(s,dist,gate,personal)
            def earned(s,dist,gate=True,personal=False,variant="base"):
                return pair(s,dist,gate,personal,variant)[0]
            def expected(variant,dist,index=0):
                return sum(w*pair(s,dist,variant=variant)[index] for s,w in lattice(lv,lane,variant))*100/size
            d=.35 if lane.startswith("ranged") else 0
            result={n:summary(choose(s,d),d) for n,s in VIEWS.items()}
            result["N20"]=summary(choose(VIEWS["N"],0),0)
            result["N60"]=summary(choose(VIEWS["N"],1),1)
            result["A20"]=summary(choose(VIEWS["A"],0),0)
            result["Xt20"]=summary(choose(VIEWS["Xt"],0),0)
            for v in ("base","scarce","rich","own_only","no_build","double_build"):result[v]=expected(v,d)
            result["unit"]=expected("base",d,1)
            result["ungated"]=sum(w*earned(s,d,False) for s,w in lattice(lv,lane))*100/size
            result["potential"]=sum(w*choose(s,d).score(d) for s,w in lattice(lv,lane))*100/size
            result["nativeUsed"]=earned(Access(),d)*100/size
            result["personal"]=sum(w*earned(s,d,True,True) for s,w in lattice(lv,lane))*100/size
            for n,state in VIEWS.items():
                total,unit=pair(state,d)
                result[n]["attributed"]=total*100/size
                result[n]["unitAttributed"]=unit*100/size
            result["alternatives"]={str(k):[round(a,6),name] for k,(a,name) in scope_costs(scope).items()}
            result["optional_routes"]=[]
            if lane.endswith("aoe"):
                for v,_ in vals:
                    if v.route.access==Access(build=1) and v.route.name in ("Acid Splash","龙裔吐息","翠炎剑·命中并跳火"):
                        result["optional_routes"].append([v.route.name,v.hp,credit(v,0,True,True,scope=scope)[0],credit(v,d,True,True,scope=scope)[0],exchange(v.route)])
            result["all20"]=expected("base",0)
            result["all60"]=expected("base",1) if d else result["all20"]
            # Cumulative contribution of source access under exactly the same states.
            factors=[]
            for stage in range(7):
                def limited(s):
                    return Access(s.spend if stage>=1 else 0,s.build if stage>=2 else 0,
                                  (s.gear if stage>=5 else min(1,s.gear)) if stage>=3 else 0,
                                  (s.allies if stage>=6 else min(1,s.allies)) if stage>=4 else 0,
                                  s.special if stage>=5 else 0)
                factors.append(sum(w*earned(limited(s),d) for s,w in lattice(lv,lane))*100/size)
            assert math.isclose(factors[-1],result["base"],abs_tol=1e-7)
            result["gains"]=[factors[i]-factors[i-1] for i in range(1,7)]
            if party:
                from .subclasses.party_model import mechanisms
                result["formerSupport"]=sum(w*regular(s,d)[0] for s,w in states(lv,lane))*100/size
                result["withoutAlly"]=sum(w*regular(replace(s,allies=0),d)[0] for s,w in lattice(lv,lane))*100/size
                estimates={}
                for method,p in mechanisms(lv,lane,target).items():
                    if not p:continue
                    part=0.; given=0.
                    for s,w in lattice(lv,lane):
                        if not s.allies:continue
                        baseline=regular(replace(s,allies=s.allies-1),d)
                        value=regular(s,d) if method=="conventional" else support.best(method,s,d,True,False,baseline,scope)
                        part+=w*p*(value[0]-baseline[0])
                        given+=w*p
                    estimates[method]=[given,100*part/size]
                result["partySources"]=estimates
            result["se_bound"]=sum(w*max(choose(s,d).se,choose(s,d).fallback.se if choose(s,d).fallback else 0)
                                   for s,w in lattice(lv,lane))*100/size
            return result
        tags={v.route.deploy for v,_ in full_vals}|{requirement(alt) for alt,_,_ in opps}
        scopes=relevant_scopes(deployments,tags,lane=lane)
        outcomes={scope:score_scope(scope) for scope in scopes["base"]}
        result=combine_scopes(scopes,outcomes)
        result["target"]=target
        result["routes"]=len(by_lane[lane]);result["finalists"]=len(vals)
        table[lane]=result
    return lv,cls,table
