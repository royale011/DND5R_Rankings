"""Long preparation, distinct from the one-action warning in Access.special."""
from collections import defaultdict
from functools import lru_cache
from math import fsum
from ..scoring import VIEWS
from dpr.area_conditions import CONDITIONS, PreparedScopes, condition_distribution, no_deployment_scope

EMPTY=frozenset()
VARIANTS=("base","scarce","rich","own_only","no_build","double_build","extreme")


@lru_cache(None)
def required(tag):
    return frozenset(tag.split("+")) if tag else EMPTY


def allowed(tag, scope):
    return not tag or required(tag)<=scope


def preparation(cls,level,spec,option):
    if cls=="Artificer" and "@elements" in option:
        from .artificer_elements import timing_weights
        timing={v:timing_weights("rich" if v=="extreme" else v) for v in VARIANTS}
        if "+simulacrum" in option or "+magen" in option:
            from .paladin_paths import split_build
            original=preparation(cls,level,spec,split_build(option)[0])
            timing={v:{a|b:p*q for a,p in timing[v].items() for b,q in original[v].items()} for v in VARIANTS}
        return PreparedScopes(timing,cls,level,spec,option)
    from dpr.simulacrum_funding import funding_tag, funding_weights
    from .simulacrum_sources import methods
    from .planar import planar_weights
    from .transformation import form_deployment_weight
    out={}
    ways=methods(cls,level,spec,option)
    for v in VARIANTS:
        # One principal long project before the encounter. Distinct actors, time,
        # material and finite casting opportunities keep the choices auditable.
        source=v if v in ("base","scarce","rich","extreme") else "base"
        sources=funding_weights(cls,level,spec,option,source)
        sim=fsum(sources.values())
        form=form_deployment_weight(cls,level,spec,source)
        planar=planar_weights(cls,level,spec,source)
        if v=="own_only":
            planar={**planar,"ally":0.,"gate":0.}
        if not (0<=sim<=1 and 0<=form<=1 and all(0<=x<=1 for x in planar.values()) and sum(planar.values())<=1):
            raise ValueError(("invalid preparation shares",cls,level,v,sim,form,planar))
        remain=(1-sim)*(1-form)
        site=(.015 if level==9 else .035) if cls=="Cleric" and level>=9 else 0.
        site*= {"scarce":.25,"rich":2.,"extreme":3.}.get(v,1.)
        values={**{funding_tag(way,ways):p for way,p in sources.items()},"form":(1-sim)*form,
                **{k:remain*x for k,x in planar.items()},
                "hallow_site":remain*(1-sum(planar.values()))*site,
                "":remain*(1-sum(planar.values()))*(1-site)}
        from .magen import preparation as magen_share,source as magen_source
        golem=values[""]*magen_share(cls,level,spec,source,option)
        if golem:
            values["magen"]=golem
            values[""]-=golem
        scopes=defaultdict(float)
        for tag,p in values.items():
            if not p:continue
            state=required(tag)
            if cls=="Cleric" and level>=10:
                # At most one of the two distinct encounters can receive a fresh DI.
                day={"scarce":.22,"rich":.5,"extreme":1.}.get(v,.35)
                if tag=="sim_intervention" or (tag=="simulacrum" and ways==("intervention",)):
                    day=0.  # the benchmark for this copy already used the 2d4-rest Wish
                if tag=="magen" and magen_source(cls,level,spec,option)=="intervention":day=0.
                opportunity="intervention"
            elif level>=10 and cls in ("Fighter","EldritchKnight","Warlock","Monk","ValorTurret"):
                # Conditional on one actual helper-slot in the route. A willing
                # cleric, its daily use, and depleted recoverable resources must coincide.
                day=0. if v=="own_only" else {"scarce":.012,"rich":.06,"extreme":1.}.get(v,.03)
                opportunity="prayer"
            else:
                day=0.;opportunity=""
            scopes[state]+=p*(1-day)
            if day:scopes[state|{opportunity}]+=p*day
        out[v]=dict(scopes)
        if abs(fsum(scopes.values())-1)>1e-12:raise ValueError("deployment probabilities do not sum to one")
    return PreparedScopes(out,cls,level,spec,option)


def relevant_scopes(distributions,tags,lane=None):
    possible=frozenset(x for tag in tags for x in required(tag))
    if not distributions or not possible:return {v:{EMPTY:1.} for v in VARIANTS}
    result={}
    use_conditions=bool(possible & CONDITIONS) and isinstance(distributions,PreparedScopes)
    # A five-foot formation cannot unlock an untrained greataxe. For the new
    # source/geometry intersections, merge only scopes which satisfy exactly
    # the same emitted conjunctions, including the owner's opportunity costs.
    from dpr.cleave import NAMES as mastery_conditions
    requirements=tuple(required(t) for t in tags if t)
    collapse=bool(possible & mastery_conditions.keys())
    projected={}
    def eligible(s):
        if not collapse:return s
        if s not in projected:
            projected[s]=frozenset().union(*(need for need in requirements if need<=s))
        return projected[s]
    for v,scopes in distributions.items():
        grouped=defaultdict(float)
        if use_conditions:
            terrain=condition_distribution(distributions.owner,possible,v,lane)
            for scope,p in scopes.items():
                for condition,q in terrain.items():grouped[eligible((scope&possible)|condition)]+=p*q
        else:
            for scope,p in scopes.items():grouped[scope&possible]+=p
        result[v]=dict(grouped)
    all_scopes={EMPTY}.union(*(r.keys() for r in result.values()))
    if use_conditions:all_scopes.update(no_deployment_scope(s) for s in tuple(all_scopes))
    for r in result.values():
        for scope in sorted(all_scopes,key=lambda s:tuple(sorted(s))):r.setdefault(scope,0.)
    return result


def scope_name(scope):
    return "+".join(sorted(scope)) if scope else "ordinary"


def combine_scopes(shares, results):
    # The base is always retained as the counterfactual, even if its central
    # share is zero. HP produced by a unit is distinct from its marginal gain.
    base=results[EMPTY]
    out=base.copy()
    keys=("base","unit","scarce","rich","own_only","no_build","double_build","gains",
          "all20","all60","nativeUsed","ungated","potential","personal","se_bound",
          "formerSupport","withoutAlly")
    def pairs(variant="base"):
        return [(p,results[s]) for s,p in shares[variant].items() if p]
    has_conditions=any(s&CONDITIONS for s in results)
    native=defaultdict(float)
    if has_conditions:
        for s,p in shares["base"].items():
            if p:native[no_deployment_scope(s)]+=p
    for k in keys:
        if k not in base:continue
        group=pairs(k if k in VARIANTS else "base")
        if k=="gains":out[k]=[fsum(p*r[k][i] for p,r in group) for i in range(6)]
        else:out[k]=fsum(p*r[k] for p,r in group)
    if "partySources" in base:
        out["partySources"]={m:[fsum(p*r["partySources"][m][i] for p,r in pairs()) for i in (0,1)]
                             for m in base["partySources"]}
    for n in (*VIEWS,"N20","N60","A20","Xt20"):
        group=pairs()
        if n=="X0":group=[(p,results[s]) for s,p in native.items()] if has_conditions else [(1.,base)]
        if n in ("Xs","Xt","Xt20","sacrifice"):
            group=[(1.,max((r for _,r in pairs("extreme")),key=lambda rec:rec[n]["damage"]))]
        v=group[0][1][n].copy()
        for key,val in v.items():
            if isinstance(val,(int,float)) and key!="reach":
                v[key]=fsum(p*r[n][key] for p,r in group)
        routes=defaultdict(float)
        for p,r in group:routes[r[n]["route"]]+=p
        if len(routes)>1:
            v["route"]=" / ".join(f"{name} {pct:.1%}" for name,pct in sorted(routes.items(),key=lambda kv:-kv[1]))
            v["ledger"]=("按实际地形、已选法术和部署机会混合。每种状态的具体路线、资源、伤害来源见 deployment-profiles.csv.gz。"
                         if has_conditions else "按战前实际部署机会混合。每种状态的具体路线、资源、伤害来源见 deployment-profiles.csv.gz。")
        out[n]=v
    out["noLongPrep"]=fsum(p*results[s]["base"] for s,p in native.items()) if has_conditions else base["base"]
    cold=[results.get(frozenset((f"element_{i}_0_0",))) for i in (1,2)]
    if all(cold):
        out["noLongPrep"]=fsum(v["base"] for v in cold)/2
        raw=out["X0"].copy()
        for key,value in raw.items():
            if isinstance(value,(int,float)) and key!="reach":
                raw[key]=fsum(v["X0"][key] for v in cold)/2
        raw["route"]="两场各自冷启动／"+ "；".join(v["X0"]["route"] for v in cold)
        out["X0"]=raw
    out["deployments"]={}
    if len(results)>1:
        for scope,r in results.items():
            item={k:r[k] for k in ("base","unit","scarce","rich","own_only")}
            if all(cold):
                phase=next((i for i in (1,2) if any(t.startswith(f"element_{i}_") for t in scope)),None)
                item["noLongPrep"]=cold[phase-1]["base"] if phase else out["noLongPrep"]
            if has_conditions:item["noLongPrep"]=results[no_deployment_scope(scope)]["base"]
            item["weights"]={v:shares[v][scope] for v in VARIANTS}
            for n in VIEWS:
                item[n]={k:r[n][k] for k in ("raw","damage","unitRaw","unitDamage","pct","attributed","unitAttributed","route","ledger")}
            out["deployments"][scope_name(scope)]=item
    return out
