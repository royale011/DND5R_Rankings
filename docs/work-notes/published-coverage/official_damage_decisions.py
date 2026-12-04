"""A sufficient equality test for two single-target scoring decisions at the same level."""
from collections import defaultdict
from dataclasses import astuple,replace
import hashlib
from functools import cache
import inspect
import json

from dpr.resource_matrix import engine
from dpr.resource_matrix.opportunity import universal
from dpr.resource_matrix.subclasses import deployment,party_model

@cache
def verified_source():
    functions=(engine.solve_class_level,party_model.PartyChoices,party_model._rank_seeds,deployment.combine_scopes)
    encoded=b"\n".join(inspect.getsource(fn).encode() for fn in functions)
    return hashlib.sha256(encoded).hexdigest()=="f69193dddeeb292944024a0bc6beb1e6e612c10b9941270e71de1a00842cb882"


def digest(value):
    data=json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":"))
    return hashlib.sha256(data.encode()).digest()


def seed_identity(v):
    if v is None:return None
    r=v.route
    return (r.name,r.turns,astuple(r.access),r.reach,r.ledger,r.loadout,r.boon,r.conc,
            r.occupied,r.portable_area,r.deploy,r.unit_opportunity,r.conditions,
            v.raw,v.hp,v.kill,v.se,v.unit_raw,v.unit_hp,v.free_hp,v.free_unit_hp,seed_identity(v.fallback))


def decisions(cls,lv,lane,sheet,scopes,sample):
    """Compare every regular/reserved result, every external seed and every actual weight."""
    if not verified_source():raise ValueError("计分器变更，需要重新验证决策等价条件")
    if lane.endswith("aoe"):raise ValueError("范围行动需要队友的同目标动作报价")
    normal=party_model.PartyChoices;combine=deployment.combine_scopes
    calls={};seeds=[];partitions=[]
    class Inputs:
        def __init__(self,owner,level,col,target,values,sampler,n,seed,credit,counter=None):
            if counter is not None:raise ValueError("unexpected external opportunity")
            groups=defaultdict(list)
            for v,_ in values:
                r=v.route
                if r.access.allies>=2 or r.access.special>=2 or universal(r) or r.portable_area:continue
                groups[r.access,r.reach>=60,r.occupied,r.deploy].append(v)
            for signature,group in groups.items():
                seeds.append((astuple(signature[0]),*signature[1:],
                              [digest(seed_identity(v)).hex() for v in party_model._rank_seeds(group,target)]))
        def value(self,state,dist,gate,personal,regular,scope,variant="base"):
            states=(state,replace(state,allies=state.allies-1)) if state.allies else (state,)
            for s in states:
                key=repr(("regular",astuple(s),dist,gate,personal,tuple(sorted(scope)),variant))
                actual=regular(s,dist,gate,personal)
                if key in calls and actual!=calls[key]:raise ValueError(key)
                calls[key]=actual
            return regular(state,dist,gate,personal)
        def best(self,method,state,dist,gate,personal,baseline,scope):
            key=repr(("best",method,astuple(state),dist,gate,personal,tuple(sorted(scope))))
            if key in calls and calls[key]!=baseline:raise ValueError(key)
            calls[key]=baseline
            return baseline
    def weights(shares,outcomes):
        partitions.append([(v,[(tuple(sorted(state)),w) for state,w in states.items()]) for v,states in shares.items()])
        return combine(shares,outcomes)
    try:
        party_model.PartyChoices=Inputs;deployment.combine_scopes=weights
        _,_,tables=engine.solve_class_level(cls,lv,256,8192,engine.SEED,portfolios=sheet,simulation=sample,
                                            lanes=[lane],party=True,deployments=scopes)
    finally:
        party_model.PartyChoices=normal;deployment.combine_scopes=combine
    result=tables[lane]
    candidates=result.pop("routes");final=result.pop("finalists")
    return digest((result,calls,seeds,partitions)),candidates,final
