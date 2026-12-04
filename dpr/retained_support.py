"""Reconstruct a previously selected assisted action from the CURRENT legal rules.

A historical name is a search hint. If the current character cannot produce
the weapon, spell, actual item or ally transformation, no candidate is added.
"""
from .resource_matrix.display import localized
from .resource_matrix.engine import extend
from .resource_matrix.model import targets
from .resource_matrix.resources import assistance,equipment_routes
from .resource_matrix.subclasses.actor_origins import mark_origins
from functools import lru_cache
from pathlib import Path
import csv
ROOT=Path(__file__).resolve().parents[1]
REGISTRY=ROOT/"docs/work-notes/published-coverage/dpr-retained-actions.csv"
def parts(text):
    import re
    return {re.sub(r"\s+\d+(?:\.\d+)?%$","",v.strip()) for v in text.split(" / ") if v.strip()}
def witnesses(cls,lv,lane,base,requested):
    if not requested:return []
    target=targets()[lv,lane];chassis="Fighter" if cls=="EldritchKnight" else cls
    actual=mark_origins(cls,lv,lane,extend(cls,lv,lane,base,target))
    present={localized(r.name) for r in actual}
    wants=set(requested)-present
    if not wants:return []
    def prefix(r):return any(name.startswith(localized(r.name)+"／") for name in wants)
    sources=[r for r in actual if not r.access.allies and prefix(r)]
    # A missing item projection can have disappeared one stage earlier in the
    # same screening. Search only the equipment that its real precursor can use.
    seeds=[r for r in base if not r.access.allies and not r.access.gear and prefix(r)]
    if seeds:sources.extend(r for r in equipment_routes(chassis,lv,lane,seeds) if prefix(r) or localized(r.name) in wants)
    out={}
    for r in sources:
        if localized(r.name) in wants:out[repr(r),r.deploy,r.conditions,r.unit_opportunity]=r
        for new in assistance(chassis,lv,lane,r):
            if localized(new.name) in wants:out[repr(new),new.deploy,new.conditions,new.unit_opportunity]=new
    return list(out.values())

def calculate(cls,lv,lane,spec,option,initial,requested,coarse,samples,seed,sampler):
    from .resource_matrix.engine import solve_class_level
    from .resource_matrix.subclasses.measure import make_portfolios
    from .resource_matrix.subclasses.deployment import preparation
    ports=make_portfolios(cls,lv,spec,option,initial)
    extra=witnesses(cls,lv,lane,ports[lane],requested)
    if not extra:return None,()
    ports[lane]=[*ports[lane],*extra]
    _,_,values=solve_class_level(cls,lv,coarse,samples,seed,portfolios=ports,simulation=sampler,
        lanes=[lane],party=True,deployments=preparation(cls,lv,spec,option))
    return values[lane],tuple(sorted({localized(r.name) for r in extra}))

@lru_cache(None)
def registered(stamp=None):
    if not REGISTRY.is_file():return {}
    indexed={}
    with REGISTRY.open(encoding="utf-8-sig",newline="") as fp:
        for r in csv.DictReader(fp):
            indexed.setdefault((r["测算底盘"],int(r["等级"])),{}).setdefault((r["身份"],r["固定代码"],r["lane"]),set()).add(r["已复核动作"])
    return indexed

def apply_published(cls,lv,raw,coarse,samples,seed):
    if not REGISTRY.is_file():return raw
    cases=registered(REGISTRY.stat().st_mtime_ns).get((cls,lv),{})
    if not cases:return raw
    from .resource_matrix.engine import native,node
    from .resource_matrix.model import LANES
    from .resource_matrix.subclasses.catalog import catalog
    specs={s.key:s for s in catalog()};initial={l:native(cls,lv,l) for l in LANES}
    for (key,opt,lane),requested in cases.items():
        if key not in raw or opt not in raw[key]:continue
        new,_=calculate(cls,lv,lane,specs.get(key),opt,initial,requested,coarse,samples,seed,node)
        if new is not None:raw[key][opt][lane]=new
    return raw

