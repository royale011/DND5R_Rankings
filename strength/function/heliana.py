"""Funded Heliana subclass branches on their actual advancement and preparation windows."""
from copy import deepcopy
from collections import defaultdict
from dataclasses import replace
from functools import cache
from pathlib import Path
import re
import sys
from .core import *
from strength.damage.printed_choices import CUISINE,BIOMANCY,variants,at_acquisition

TARGETS=(CUISINE,BIOMANCY)


def shared_choice_signature():
    """The functional choice rules do not depend on the DPR reporting functions in the same module."""
    import ast
    import inspect
    from strength.damage import printed_choices as pc
    bodies=[ast.dump(ast.parse(inspect.getsource(fn)),include_attributes=False) for fn in (pc.variants,pc.at_acquisition,pc._at_six)]
    return hashlib.sha256(packed([pc.CUISINE,pc.BIOMANCY,pc.PATISSIER,bodies]).encode()).hexdigest()


@cache
def culinary_spells(c):
    return next(extra for n,w,extra in variants(CUISINE,6,at_acquisition(c)) if n=="Patissier")


@cache
def chef_cohorts(level):
    if str(PUB) not in sys.path:sys.path.insert(0,str(PUB))
    from legacy_checks import counterfactual
    table=defaultdict(lambda:defaultdict(float))
    for w,c in counterfactual(CUISINE,level,False):
        key=tuple(c.stat(a) for a in ("str","dex","con","int","wis","cha")),bool(c.feat_at)
        table[key][culinary_spells(c)]+=w
    return {k:tuple((x,v/sum(weights.values())) for x,v in sorted(weights.items())) for k,weights in table.items()}


def apply(raw,key,label,extra=(),*,preserve_paid=False,regime='on'):
    # The JS actor also switches SCC worlds. An independent printed grant belongs
    # to the pre-SCC character; applying it afterwards loses it at the second switch.
    if preserve_paid and key==CUISINE and label=='Patissier' and raw.get('barbsSource'):
        if str(PUB) not in sys.path:sys.path.insert(0,str(PUB))
        from barbs_profiles import normalize_profile
        given=apply(normalize_profile(raw,'legacy'),key,label,extra)
        return normalize_profile(given,regime)
    p=deepcopy(raw);lv=p["level"];pub=p.get("publication")
    if not pub or lv<3:return p
    flags={"identity":key,"style":label,"extra_spells":list(extra)}
    pub["helianaFunded"]=flags
    if key==CUISINE:
        if label in ("Slow Cooking","Fast Food"):
            # Ordinary breastplate is the fixed sixth-level purchase; the
            # musician retains their stealth capability. A shield occupies a hand.
            dex=p["stat"][1];item=sum(n in p["gear"] for n in ("cloak","ring"))
            p["ac"]=max(p["ac"],14+min(2,dex)+item+2*(label=="Slow Cooking"))
            fast=label=="Fast Food"
            def weapon(name,reach,long,die,kind):
                return {"name":name,"range":reach,"longRange":long,"flat":dex,"hit":dex+p["pb"],"dice":1,"die":die,"type":kind,"crit":20,"edge":0}
            pub["weapon"]=[weapon("Shortbow",80,320,6,"piercing") if fast else weapon("Dagger",20,60,4,"piercing"),
                           weapon("Dagger",5,5,4,"piercing") if fast else weapon("Rapier",5,5,8,"piercing")]
            if fast:p["atts"]=max(2,p["atts"])
        if label=="Patissier":
            p["known"]=list(dict.fromkeys([*p["known"],*extra]))
            p["releasable"]=[n for n in p["releasable"] if n not in extra]
    else:
        flags["improvements"]=(["Third Leg"] if lv>=6 else [])+(["Scales"] if lv>=10 else [])+(["Spidersense"] if lv>=14 else [])
        if lv>=6:p["speed"]+=10
        if lv>=10 and not p["flags"].get("armor") and not (pub.get("equipment") or {}).get("wornArmor"):p["ac"]+=1
    return p


def portfolio(raw,key,*,preserve_paid=False,regime='on'):
    if key not in TARGETS or raw["level"]<3:return [(1.,raw)]
    opts=variants(key,raw["level"])
    out=[]
    for label,w,_ in opts:
        if label=="Patissier":
            m=(tuple(raw["stat"]),bool(raw["evocation"]));book=chef_cohorts(raw["level"])
            if m not in book:raise ValueError(("unmatched fixed sixth-level chef career",raw["level"],m,list(book)))
            for spells,f in book[m]:out.append((float(w)*f,apply(raw,key,label,spells,preserve_paid=preserve_paid,regime=regime)))
        else:out.append((float(w),apply(raw,key,label)))
    return out


@cache
def biomancy_spells():
    fname="Loot Tavern; Heliana's Guide To Monster Hunting.json"
    d=json.loads((ROOT/"5etools-homebrew/collection"/fname).read_bytes())
    return set(("False Life","Longstrider","Alter Self","Darkvision","Spider Climb","Haste","Water Breathing","Stoneskin","Flesh to Stone","Simulacrum","Shapechange"))|{r["name"] for r in d.get("spell",[]) if r.get("school")=="BM" or "biomancy" in r.get("subschools",[])}
