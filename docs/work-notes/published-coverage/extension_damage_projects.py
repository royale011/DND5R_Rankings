"""Long projects use separate actors, a physical template and paid prior-day resources."""
from dataclasses import replace
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import Route,Access,targets
from dpr.resource_matrix.subclasses import magen,simulacrum,planar
from dpr.resource_matrix.subclasses.simulacrum_copy import CopyPlan,as_copy
from extension_damage_spells import bind,official_spells


def sim_ways(s):
    if "+simulacrum" in s.career:return ("boon",)
    use=[]
    if "Simulacrum" in s.known and max(s.pool,default=0)>=7:use.append("spell")
    if "Wish" in s.known and max(s.pool,default=0)>=9:use.append("wish")
    return tuple(use)


def construct(s):
    if "+magen" in s.career:return "boon"
    if "Create Magen" in s.known and max(s.pool,default=0)>=7:return "native"
    if "Wish" in s.known and max(s.pool,default=0)>=9:return "wish"
    return ""


def rates(s,variant):
    env=variant if variant in ("scarce","rich","extreme") else "base"
    rare=env=="scarce";rich=env in ("rich","extreme")
    ways=sim_ways(s);tot=0.
    if "spell" in ways or "boon" in ways:
        market=(.45 if s.lv<17 else .62 if s.lv<19 else .70)*(.52 if rare else 1.32 if rich else 1.)
        downtime=(.48 if s.lv<17 else .56)*(.75 if rare else 1.25 if rich else 1.)
        # The 7th-level spell is actually on this fixed, paid sheet.
        tot=min(.95,market)*min(.90,downtime)
    if "wish" in ways:tot+=(1-tot)*(.33 if rare else .67 if rich else .5)
    method=construct(s)
    if method:
        fn=bind(magen.preparation,source=lambda *args:method)
        mg=fn(s.cls,s.lv,None,variant,s.career)
    else:mg=0
    return tot,mg


def standins(s,lane,base):
    near=lane.startswith("close");target=targets()[s.lv,lane];out=[]
    how=construct(s)
    if how:
        create=bind(magen.routes,source=lambda *args:how)
        out+=create(s.cls,s.lv,lane,None,base,s.career)
    if not sim_ways(s):return out
    owners=simulacrum._owners(base,target,lane)
    blank=[r for r in base if not r.access.gear and not r.deploy and not r.portable_area and r.loadout not in ("独立物品","本职形态") and
           not r.conc and not r.access.spend and not any(e.get("pet") or e.get("castSpell") and not e.get("cantrip") for turn in r.turns for e in turn)]
    def best(candidates):
        found=[]
        for reach in ((0,) if near else (0,60)):
            possible=[r for r in candidates if r.reach>=reach]
            if possible:
                r=max(possible,key=lambda route:engine.rough(route,target))
                if r not in found:found.append(r)
        return found
    for way in sim_ways(s):
        pool=list(s.pool)
        expense=7 if way=="spell" else 9 if way=="wish" else 0
        if expense:
            eligible=[r for r in pool if r>=expense]
            if not eligible:continue
            pool.remove(min(eligible))
        copies=[]
        for stage,stock in (("empty",()),("used",tuple(pool[1:])),("fresh",tuple(pool))):
            candidates=list(blank)
            if stock:
                copy=replace(s,snapshot=stock)
                candidates.extend(r for r in official_spells(copy,lane) if
                                  not r.access.gear and not r.access.special and not r.portable_area and not r.deploy and
                                  r.loadout=="施法" and not any(e.get("pet") for t in r.turns for e in t))
            for r in best(candidates):
                conc=next((e["castSpell"] for tr in r.turns for e in tr if e.get("castSpell")),"持续手段") if r.conc else ""
                copies.append(CopyPlan(r.name,[[as_copy(e) for e in tr] for tr in r.turns],r.reach,stage,
                    slots=stock,concentration=conc,note="真实本体快照，制造前已扣对应七/九环位；副装备独立，不能再复制。",build=r.access.build))
        shared=best(blank);free=next((p for p in copies if p.stage=="empty"),None)
        cost=max((engine.rough(r,dict(target,count=1)) for r in shared),default=0.) if lane.endswith("aoe") else 0.
        for owner in owners:
            for cp in copies:
                if len(cp.turns)>len(owner.turns):cp=replace(cp,turns=cp.turns[:len(owner.turns)])
                merged=simulacrum._merge(owner,cp,way,s.lv,lane,free,cost)
                if merged:out.append(merged)
    return out
