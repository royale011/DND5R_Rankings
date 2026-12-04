"""A printed damage action can be evaluated against a newly declared numerical target."""
from contextlib import contextmanager
from math import isfinite
from .store import LANES

TARGET_ID="damage.target"

def applies(sc,who,lv,lane):
    p=sc.get("parameters",{})
    return ((not p.get("identities") or who in p["identities"]) and (not p.get("levels") or lv in p["levels"])
            and (not p.get("lanes") or lane in p["lanes"]))

def replacement(old,parameters):
    p=parameters.get("target",{})
    if not p or set(p)-{"hp","ac","count","saves"}:
        raise ValueError(("only actual HP, AC, target count and six saving modifiers can be supplied for this generic physical target",p))
    if parameters.get("environment","standard")!="standard":
        raise ValueError("a setting-only opponent must be put in its regional encounter windows")
    new={**old,"saves":dict(old["saves"])}
    for name in ("hp","ac","count"):
        if name not in p:continue
        v=p[name]
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not isfinite(v) or v<=0:raise ValueError(("invalid target statistic",name,v))
        if name=="count" and (type(v) is not int or v not in (1,2,3)):raise ValueError("the published damage layout supports one to three targets")
        new[name]=v
    for k,v in p.get("saves",{}).items():
        if k not in old["saves"] or isinstance(v,bool) or not isinstance(v,(int,float)) or not isfinite(v):raise ValueError(("save",k,v))
        new["saves"][k]=v
    return new

@contextmanager
def targets_for_case(changes,who,lv):
    from dpr.resource_matrix.model import targets
    from .cards import native
    shape=targets();before={}
    try:
        for x in changes:
            if x["id"]!=TARGET_ID:continue
            for lane in LANES:
                if not applies(x,who,lv,lane):continue
                key=(lv,lane)
                if key in before:raise ValueError(("two replacements for the same numerical target",who,lv,lane))
                before[key]=shape[key];shape[key]=replacement(before[key],x["parameters"])
        if before:native.cache_clear()
        yield
    finally:
        shape.update(before)
        if before:native.cache_clear()
