"""Filter real spell payments, then add a priced reaction only to observed enemy d20 events."""
from collections import Counter
from contextlib import contextmanager
from dataclasses import replace
from functools import cache
from types import FunctionType
import inspect
import re
from official_damage_barbs_inputs import entry
from dpr.resource_matrix.model import Access,Route,budget,spell_data
from dpr.resource_matrix.scoring import fits

# These source effects explicitly allow an enemy-turn start/end. A caster's
# action to recast an instant spell is different from continuing a paid aura.
TICK={"Spirit Guardians","Conjure Woodland Beings","Insect Plague","Cloudkill","Wall of Fire","Moonbeam","Flaming Sphere",
      "Evard's Black Tentacles","Sickening Radiance","Blade Barrier","Incendiary Cloud","Spirit of Death","Conjure Animals"}
INNATE=("天生免位","每日免位","免槽施放","without a spell slot","不消耗法术位施放","不花费法术位施展")
@cache
def rank(name):
    record=spell_data().get(name)
    return record[0]["level"] if record else 0
def deployed(e):return bool(e.get("pet") or e.get("deployedActor") or e.get("npcId") or e.get("simulacrumActor"))
def has_save(e):
    if e.get("dunamancy") or e.get("pactWarpStart"):return True
    if e.get("kind")=="save" and e.get("stat") and e.get("dc"):return True
    link=e.get("link",{})
    if link.get("kind")=="save" and link.get("dc"):return True
    if e.get("stun") or (e.get("topple") and e.get("topple") is not True):return True
    x=e.get("onceBonus",());x=(x,) if isinstance(x,dict) else x
    return any(isinstance(v,dict) and (v.get("dc") or v.get("blindingDC")) for v in x)
def burning(e):return bool(e.get("burnDC") or e.get("burn") or e.get("burnDice") or e.get("searing"))
def source_actor(e):
    if e.get("simulacrumActor"):return 1
    return 3 if deployed(e) or e.get("offTurn") or e.get("targetEnd") or e.get("targetStart") else 0
def spell(e):return e.get("castSpell","")
def ordered_saves(r,lane):
    for i,tr in enumerate(r.turns):
        yield i,[(j,e) for j,e in enumerate(tr) if has_save(e) or burning(e)]
def present(r,payer):
    if not payer:return False
    if r.portable_area or r.loadout.startswith("独立物品"):return False
    if any(spell(e)==payer for tr in r.turns for e in tr):return True
    if payer=="Magic Missile" and ("Jim" in r.name or "吉姆" in r.name):return False
    alias={"Dissonant Whispers":"不谐低语","Magic Missile":"魔法飞弹","Feather Fall":"羽落术"}[payer]
    return payer in r.name or alias in r.name
def free(e,r):
    return bool(e.get("cantrip") or e.get("freeCast") or e.get("itemCast") or
                r.loadout.startswith("独立物品") or r.portable_area or any(s in r.ledger for s in INNATE))

def charges(cls,lv,lane,r,spend):
    # Original physical routes use the lower of each slot pair in the two
    # sustainable encounters. Reserve their printed actions before SCC.
    rep=lane.endswith("sustained") or not spend
    pool=list(budget(cls,lv,rep))
    seen=set();turn_costs=[];saves=[]
    for i,tr in enumerate(r.turns):
        names=set();paid=False
        for e in tr:
            name=spell(e)
            if source_actor(e)!=0:continue
            if name and rank(name)>0 and not free(e,r):
                ongoing=name in TICK and name in seen and r.conc
                if not ongoing:names.add(name);paid=True
            elif i==0 and burning(e) and not free(e,r):names.add("Searing Smite");paid=True
        if not names and not paid and i==0 and r.loadout.startswith("施法") and not any(spell(e) or e.get("cantrip") for e in tr) and not free({},r):
            # A real leveled slot with no old event label cannot be relabelled
            # a free spell. Such old routes keep their own-turn payment.
            if r.access.spend or re.search(r"[1-9一二三四五六七八九]环",r.name):paid=True;names.add("$unlabelled")
        for name in names:
            minimum=max(1,rank(name))
            j=next((i for i,value in enumerate(pool) if value>=minimum),None)
            if j is not None:pool.pop(j)
        seen.update(names);turn_costs.append(paid)
    return min(3,len(pool)),turn_costs

def helper_stock(lv,lane):
    return min(3,len(budget("Wizard",lv,lane.endswith("sustained"))))

def copy_stock(cls,lv,lane,r):
    if not any(e.get("simulacrumActor") for tr in r.turns for e in tr):return 0
    # The itemless/spent copy contributes its existing at-will alternatives.
    # Evidence for a slotted reaction needs a copied spellcaster with an
    # independently identified live slot snapshot.
    if "实际在场的类人供体" in r.ledger:return 0
    from dpr.resource_matrix.subclasses.simulacrum import CN
    from dpr.resource_matrix.subclasses.simulacrum_sources import copy_budget
    stage="used" if "曾用最高一位" in r.ledger else "fresh" if "资源充足并预警的新制副本" in r.ledger else "empty"
    method=next((k for k,v in CN.items() if "（"+v+"）" in r.name),None)
    ledger=re.search(r"拟像施放位序列\[([^]]*)\]",r.ledger)
    if not method or not ledger:return 0
    stock=list(copy_budget(cls,lv,None,method,stage,lane.endswith("sustained")))
    for charge in re.findall(r"\d+",ledger[1]):
        rank0=int(charge)
        reserved=next((i for i in reversed(range(len(stock))) if stock[i]>=rank0),None)
        if reserved is None:return 0
        stock.pop(reserved)
    return min(3,len(stock))

def can_hold_staff(cls,lv,r):
    if r.access.gear or r.conc and r.loadout in ("本人形态","形态"):return False
    tags=[e for tr in r.turns for e in tr if not deployed(e)]
    occupied={"longbow","shortbow","heavy crossbow","light crossbow","halberd","glaive","greatsword","maul","pike","longsword+shield"}
    if any(e.get("weapon")=="off" or e.get("weaponType") in occupied for e in tags):return False
    if any(x in r.loadout for x in ("双持","重武器","长柄","弓")):return False
    weapons=[e for e in tags if e.get("weapon")]
    if "盾" in r.loadout and not all(e.get("weaponType")=="quarterstaff" for e in weapons):return False
    trained=bool(budget(cls,lv,False)) or any(e.get("cantrip") or spell(e) and not free(e,r) for e in tags)
    return trained and not any(e.get("selfForm") or e.get("ownerForm") for e in tags)

def annotate(cls,lv,lane,r,spend,self_used,ally,staff=False):
    if r.access.spend>spend or not (self_used or ally or staff):return None
    if staff and not can_hold_staff(cls,lv,r):return None
    has=any(es for _,es in ordered_saves(r,lane))
    if not has:return None
    available,turn_costs=charges(cls,lv,lane,r,spend) if self_used else (0,[False]*len(r.turns))
    copy=copy_stock(cls,lv,lane,r) if self_used else 0;rate=helper_stock(lv,lane) if ally else 0
    a,b=(rate if ally&1 else 0),(rate if ally&2 else 0);helper_mask=(4 if a else 0)|(8 if b else 0)
    if staff:available=3 if lane.endswith("sustained") or not spend else 6
    resources=[available,copy,a,b]
    if not any(resources):return None
    turns=[];changed=False
    for i,tr in enumerate(r.turns):
        own_react=any(not deployed(v) and (v.get("offTurn") and v.get("kind")=="attack" and not v.get("newOwnerTurn") or
                     v.get("actionEconomy")=="reaction" or v.get("paladinReactionGuarantee") or v.get("ownReaction")) for v in tr)
        copy_react=any(v.get("simulacrumActor") and v.get("actionEconomy")=="reaction" for v in tr)
        copy_paid=any(v.get("simulacrumActor") and rank(spell(v)) and not free(v,r) for v in tr)
        seq=[]
        for e in tr:
            who=source_actor(e)
            if i and r.conc and spell(e) in TICK and not e.get("targetEnd"):who=3
            if e.get("dunamancy","") in ("realityTick","voidTick","darkTick","riftTick"):who=3
            mask=((1 if available and not own_react and (staff or who!=0 or not turn_costs[i]) else 0)|
                  (2 if copy and not copy_react and (who!=1 or not copy_paid) else 0)|
                  helper_mask)
            flags={}
            visible=not (e.get("sccAutomatic") or e.get("hiddenTarget") or e.get("noSight") or e.get("totalCover") or
                          spell(e)=="Dark Star")
            if visible and has_save(e) and mask:
                flags["scc"]={"mask":mask,"stock":resources}
            burnmask=(1 if available and not own_react else 0)|(2 if copy and not copy_react else 0)|helper_mask
            if visible and burning(e) and burnmask:flags["sccBurn"]={"mask":burnmask,"stock":resources}
            if flags:changed=True;seq.append(dict(e,**flags))
            else:seq.append(e)
        turns.append(seq)
    if not changed:return None
    actors=int(bool(ally&1))+int(bool(ally&2))
    cost=max(2 if ally&2 else 0,r.access.allies+actors)
    if cost>2:return None
    need="+".join(k for k in (r.deploy,"sccFirstAlly" if a else "","sccSecondAlly" if b else "") if k)
    return r.variant(name=r.name+"／"+("附法法杖" if staff else "本人及支援" if self_used and ally else "本人" if self_used else "支援")+"银光锐语",
          reach=min(60,r.reach),turns=turns,deploy=need,access=replace(r.access,spend=spend,allies=cost,gear=max(r.access.gear,int(staff))),
          ledger=r.ledger+" 看见60尺内实际成功的敌方D20后付实际槽、一次反应；不同施法者分别付费，另一受益者下次D20优势，自动结果不可重掷。")

def options(cls,lv,lane,source,self_used,payer,ally=False):
    out=[]
    for r in source:
        if self_used and present(r,payer):continue
        out.append(r)
        if ally:
            if not any(es for _,es in ordered_saves(r,lane)):continue
            wanted={}
            for budget0 in (r.access.spend,1):
                for staff in (False,True):
                    if staff and not can_hold_staff(cls,lv,r):continue
                    for team_mask in (0,1,2,3):
                        if not (team_mask or staff or self_used):continue
                        if team_mask==3 and all(sum((e.get("targets",1) if e.get("kind")=="save" else e.get("count",1)) for _,e in es)<=1
                                                for _,es in ordered_saves(r,lane)) and helper_stock(lv,lane)>=len(r.turns):continue
                        plan=annotate(cls,lv,lane,r,budget0,self_used,team_mask,staff=staff)
                        if plan is None:continue
                        past=wanted.get((staff,team_mask))
                        if past and past.turns==plan.turns and past.access.spend<=plan.access.spend:continue
                        out.append(plan);wanted[staff,team_mask]=plan
            continue
        for budget0 in (0,1):
            if self_used:
                own=annotate(cls,lv,lane,r,budget0,True,False)
                if own:out.append(own)
    return out

@contextmanager
def patched(cls,lv,self_used,payer,ally=False):
    from dpr.resource_matrix import engine,opportunity
    import official_damage_personal as own
    orig_e,orig_o,orig_solver=engine.extend,engine.alternatives,engine.solve_class_level
    personal_e,personal_o=own.extend,own.alternatives
    def extend(c,l,lane,routes,target):
        base=[r for r in routes if not self_used or not present(r,payer)]
        expanded=orig_e(c,l,lane,base,target)
        return options(c,l,lane,expanded,self_used,payer,ally)
    def prices(c,l,lane,routes):
        adjusted=options(c,l,lane.replace("aoe","burst"),routes,self_used,payer,False)
        compared=orig_o(c,l,lane,adjusted);priced=list(compared)
        for r,kind in compared:
            if self_used:
                altered=annotate(c,l,lane.replace("aoe","burst"),r,0,True,False)
                if altered:priced.append((altered,kind))
            if ally:
                for staff,tag in ((False,"sccCostSupport"),(True,"sccCostStaff")):
                    altered=annotate(c,l,lane.replace("aoe","burst"),r,0,self_used,0 if staff else 1,staff=staff)
                    if not altered:continue
                    conditions="+".join(k for k in (r.conditions,tag) if k)
                    priced.append((altered.variant(deploy=conditions,conditions=conditions),kind))
        return priced
    engine.extend=own.extend=extend;engine.alternatives=own.alternatives=prices
    if ally:engine.solve_class_level=priced_solver(orig_solver)
    try:yield
    finally:
        engine.extend=orig_e;engine.alternatives=orig_o;own.extend=personal_e;own.alternatives=personal_o
        engine.solve_class_level=orig_solver

def cost_scope(route,scope):
    if "银光锐语" not in route.name:return scope
    if "附法法杖" in route.name:return scope|{"sccCostStaff"}
    if "支援" in route.name:return scope|{"sccCostSupport"}
    return scope

@cache
def priced_solver(original):
    # Both native and expanded scorers have the same audited credit hook. Use
    # the source inspection of the public original if another adapter is
    # already handling the new bonus-action price in its generated function.
    try:source=inspect.getsource(original)
    except (OSError,TypeError):
        from dpr.resource_matrix import engine
        from pathlib import Path
        import ast
        raw=Path(engine.__file__).read_text("utf8")
        tree=ast.parse(raw);node=next(f for f in tree.body if isinstance(f,ast.FunctionDef) and f.name=="solve_class_level")
        source=ast.get_source_segment(raw,node).replace('cost in ("两击","三击")','cost in ("两击","三击","附赠")')
    needle="            costs=counter.table(comparison,scope) if comparison is not None else scope_costs(scope)"
    if source.count(needle)!=1:raise ValueError("SCC的范围同目标替代动作接口变化")
    source=source.replace(needle,"            scope=_scc_cost_scope(v.route,scope)\n"+needle)
    imports="    from dpr.area_routing import optional_action_credit, with_free_area"
    if source.count(imports)!=1:raise ValueError("官方求解器导入发生变化")
    source=source.replace(imports,imports+"\n    from official_damage_barbs_actions import cost_scope as _scc_cost_scope")
    ns={}
    # As in the original class and paid-BA engines, the live module globals
    # (including this particular card's extend/pricing closures) are read on
    # every call. A copy here would capture the first preparation forever.
    exec(compile(source,"<matched SCC opportunity prices>","exec"),original.__globals__,ns)
    return ns["solve_class_level"]
