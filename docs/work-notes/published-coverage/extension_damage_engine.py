"""Expansion adapters: the official scorer receives the actual character, not an official class alias."""
from contextlib import contextmanager
from dataclasses import replace
import math
import inspect
from functools import lru_cache
from dpr.resource_matrix import engine,opportunity,resources,weapon_items
from dpr.resource_matrix.model import Access,Route,attack,dice,targets
from dpr.resource_matrix.subclasses import actor_origins,planar,transformation
from dpr.resource_matrix.subclasses.deployment import VARIANTS
from dpr.resource_matrix.subclasses.planar_weights import ENVIRONMENTS,binding_chance
from dpr.area_conditions import PreparedScopes
from extension_damage_spells import bind,official_spells
from extension_damage_features import direct,weapons_with_features
from extension_damage_weapons import ordinary_rows,attack_event,trained_area


def alternatives(c,lv,lane,routes):
    # Core's named fallback is not a weapon proficiency or attack score granted
    # to an expansion class. Reconstruct the two compared actions from its sheet.
    physical=list(routes);out=[]
    for r in physical:
        if r.access!=Access() or not opportunity.independent_owner(r) or len(r.turns)!=1:continue
        turn=[e for e in r.turns[0] if not (e.get("pet") or e.get("deployedActor") or e.get("offTurn") or e.get("ringFree"))]
        main=[e for e in turn if e.get("actionEconomy","attack") not in ("bonus","reaction")]
        if main:out.append((r.variant(name="同目标主动作／"+r.name,turns=[main]),False))
        bonus=[e for e in turn if e.get("actionEconomy")=="bonus"]
        if bonus:out.append((r.variant(name="同目标附赠／"+r.name,turns=[bonus]),"附赠"))
        for e in main:
            if e["kind"]=="attack" and (e.get("weaponSheet") or e.get("weapon") in ("main","off")) and not e.get("cantrip"):
                out.append((r.variant(name="同目标单击／"+r.name,turns=[[dict(e,count=1)]]),True));break
    return out


@contextmanager
def character_context(sheet):
    from dpr.resource_matrix.model import CLASSES
    if sheet.cls in CLASSES:
        yield
        return
    cls=sheet.cls;old=engine.extend;old_price=engine.alternatives;old_item=resources.physical_weapon_items
    old_exchange,old_cost,old_solve=engine.exchange,engine.action_costs,engine.solve_class_level
    from dpr.resource_matrix.subclasses import team_opportunity
    old_team_exchange=team_opportunity.exchange
    # All printed weapon identities still pass the official selection and
    # attunement machinery. Unarmed and pet events deliberately have no held object.
    item=bind(weapon_items.physical_weapon_items,AUDITED=weapon_items.AUDITED|{cls})
    def actual_extend(owner,lv,lane,base,target):
        expanded=old(owner,lv,lane,base,target)
        # An expansion caster does not qualify for a wizard grimoire, a druidic
        # sickle or a cleric's amulet by virtue of having a spell list.
        return [r for r in expanded if "／职业法器+" not in r.name]
    engine.alternatives=alternatives;engine.extend=actual_extend;resources.physical_weapon_items=item
    def exchange(r):return "附赠" if r.loadout=="附赠范围" else "单击" if r.loadout=="单击替换范围" else old_exchange(r)
    def costs(opts,samples,scope):
        actual=old_cost(opts,samples,scope)
        from dpr.resource_matrix.subclasses.deployment import allowed
        for h in (0,60):
            actual[h,"附赠"]=max(((samples[i][1],r.name) for r,label,i in opts if label=="附赠" and r.reach>=h
                                  and allowed(opportunity.requirement(r),scope)),default=(0.,"无"))
        return actual
    engine.exchange=team_opportunity.exchange=exchange;engine.action_costs=costs
    engine.solve_class_level=source_solver(old_solve)
    try:yield
    finally:
        engine.alternatives=old_price;engine.extend=old;resources.physical_weapon_items=old_item
        engine.exchange=old_exchange;engine.action_costs=old_cost;engine.solve_class_level=old_solve;team_opportunity.exchange=old_team_exchange


@lru_cache(None)
def source_solver(original):
    prior=inspect.getsource(original);key='cost in ("两击","三击")'
    if prior.count(key)!=1:raise ValueError("官方动作计价表达式变更")
    ns={};exec(compile(prior.replace(key,'cost in ("两击","三击","附赠")'),"<official scorer with paid bonus actions>","exec"),original.__globals__,ns)
    return ns[original.__name__]


def available_projects(sheet):
    known=sheet.known;maximum=max(sheet.pool,default=0)
    return ("Planar Binding" in known and maximum>=5,"Planar Ally" in known and maximum>=6,
            "Gate" in known and maximum>=9,"Wish" in known and maximum>=9)


def scopes(sheet):
    binding,ally,gate,wish=available_projects(sheet);known=sheet.known;maximum=max(sheet.pool,default=0)
    result={}
    for variant in VARIANTS:
        env=variant if variant in ENVIRONMENTS else "base"
        real,safe,jewel,sponsor,pay,agrees,contact=ENVIRONMENTS[env]
        weights={}
        if binding or wish:
            contain=.8 if "Magic Circle" in known else .30 if variant=="own_only" else .57
            weights["binding"]=real*safe*jewel*contain*(.58 if maximum==5 else .85)*binding_chance("Salamander",sheet.dc)
        if (ally or wish) and variant!="own_only":weights["ally"]=sponsor*pay*agrees*.20
        if gate and variant!="own_only":weights["gate"]=contact*.30
        if "True Polymorph" in known and (maximum>=9 or "True Polymorph" in sheet.formulas):
            weights["form"]=(.018 if env=="scarce" else .12 if env in ("rich","extreme") else .04)
        from extension_damage_projects import rates
        sim,mg=rates(sheet,variant)
        if sim:weights["simulacrum"]=sim
        if mg:weights["magen"]=mg
        masses={};remaining=1.
        for k in ("simulacrum","form","binding","ally","gate","magen"):
            chance=weights.get(k,0.)
            if chance:masses[frozenset([k])]=remaining*chance;remaining*=1-chance
        masses[frozenset()]=1-math.fsum(masses.values())
        ordinary={}
        if sheet.cls=="Tamer":ordinary["ext_pet"]=(.25 if env=="scarce" else .75 if env=="rich" else 1. if env=="extreme" else .5)
        if sheet.has("Animate Dead I"):ordinary["ext_remains"]=(.15 if env=="scarce" else .60 if env=="rich" else 1. if env=="extreme" else .35)
        if sheet.has("What Goes Bump in the Night"):ordinary["ext_vermin"]=(.15 if env=="scarce" else .65 if env=="rich" else 1. if env=="extreme" else .4)
        if sheet.subject.name=="Order of the Mutant" and sheet.lv>=3:ordinary["ext_mutagen"]=(.35 if env=="scarce" else .86 if env=="rich" else 1. if env=="extreme" else .65)
        if "Foresight" in sheet.known and (maximum>=9 or "Foresight" in sheet.formulas):ordinary["ext_foresight"]=(.25 if env=="scarce" else .80 if env=="rich" else 1. if env=="extreme" else .55)
        if "Shapechange" in sheet.known:ordinary["ext_jade"]=(.40 if env=="scarce" else .90 if env=="rich" else 1. if env=="extreme" else .70)
        if sheet.cls=="Gunslinger":
            tech=.04 if env=="scarce" else .58 if env=="rich" else 1. if env=="extreme" else .20
            modern=.005 if env=="scarce" else .22 if env=="rich" else 1. if env=="extreme" else .035
            masses={st|flags:v*w for st,v in masses.items() for flags,w in ((frozenset(),1-tech),(frozenset(["ext_industrial"]),tech-modern),
                (frozenset(["ext_industrial","ext_modern"]),modern)) if w}
        if sheet.cls=="Magus" and sheet.lv>=2:ordinary["ext_mark_ready"]=(.15 if env=="scarce" else .75 if env=="rich" else 1. if env=="extreme" else .40)
        if sheet.has("Nature's Mask"):ordinary["ext_nature_form"]=(.42 if env=="scarce" else .90 if env=="rich" else 1. if env=="extreme" else .70)
        if sheet.has("Liar's Dice [Maneuver]"):ordinary["ext_bluff_called"]=(.25 if env=="scarce" else .75 if env=="rich" else 1. if env=="extreme" else .5)
        for tag,p in ordinary.items():
            masses={st|flag:v*q for st,v in masses.items() for flag,q in ((frozenset(),1-p),(frozenset([tag]),p)) if q}
        result[variant]=masses
    return PreparedScopes(result,sheet.cls,sheet.lv,None,sheet.career)


def portfolios(sheet):
    from dpr.resource_matrix.model import LANES
    base={}
    for lane in LANES:
        weapons=ordinary_rows(sheet,lane)
        routes=[*weapons,*trained_area(sheet,lane),*weapons_with_features(sheet,lane,weapons),*direct(sheet,lane),*official_spells(sheet,lane)]
        from extension_damage_contracts import blood,illrigger,pug,psion
        generator={"Blood Hunter":blood,"Illrigger":illrigger,"Pugilist":pug,"Psion":psion}.get(sheet.cls)
        if generator:routes+=generator(sheet,lane,routes)
        from extension_damage_tactics import wilderness,warlord
        routes+=wilderness(sheet,lane,routes)+warlord(sheet,lane,routes)
        from extension_damage_magic import apothecary,kindred,magus,mystic
        sources={"Kindred":kindred,"Magus":magus,"Apothecary":apothecary,"Mystic":mystic}
        if sheet.cls in sources:routes+=sources[sheet.cls](sheet,lane,routes)
        from extension_damage_branches import feature_schedules
        routes+=feature_schedules(sheet,lane,routes)
        from extension_damage_gear import gun,options as book_items
        routes+=gun(sheet,lane)
        from extension_damage_companions import companion_turn
        routes+=companion_turn(sheet,lane,routes)
        from extension_damage_buffs import schedules,spells_on_pet
        routes+=schedules(sheet,lane,routes)+spells_on_pet(sheet,lane)
        from extension_damage_conditions import conditioned
        routes+=conditioned(sheet,lane,routes)
        routes+=book_items(sheet,lane,routes)
        from extension_damage_late import apply as late
        routes=late(sheet,lane,routes)
        from extension_damage_finish import routes as finish
        routes=finish(sheet,lane,routes)
        from extension_damage_diseases import additional as disease_spells
        routes=disease_spells(sheet,lane,routes)
        from extension_damage_warlord import additional as package_actions
        routes=package_actions(sheet,lane,routes)
        from extension_damage_maneuvers import additional as risk_actions
        routes=risk_actions(sheet,lane,routes)
        if sheet.career.startswith("evocation"):
            from dpr.resource_matrix.subclasses import resources as origin
            from casting_book import base_subject
            hd=base_subject(sheet.cls).obj.get("hd",{}).get("faces",8)
            fn=bind(origin.empowered,dice_size=lambda _:hd,spell_data=lambda:{n:(r,set()) for n,r in sheet.spells.items()})
            routes=fn(sheet.cls,sheet.lv,lane,routes)
        if "+overload" in sheet.career:
            from dpr.resource_matrix.subclasses.other_resources import overload
            # Only actual slotted spells; the common routine explicitly checks
            # the spell's source and rank. Keep third-party spells separately.
            from dpr.resource_matrix.model import spell_data
            shared=[r for r in routes if all(e["castSpell"] in spell_data() for tr in r.turns for e in tr if e.get("castSpell"))]
            routes=[r.variant(boon=False) for r in routes if r not in shared]+overload(sheet.lv,shared)
        special=bind(planar.planar_routes,capabilities=lambda *args:available_projects(sheet))
        if any(available_projects(sheet)):routes+=special(sheet.cls,sheet.lv,lane,None,routes)
        from extension_damage_projects import standins
        routes+=standins(sheet,lane,routes)
        if "+" in sheet.career:routes=[r.variant(boon=False) for r in routes]
        # A real same-build 60-foot plan backs every short bow/throw itinerary.
        # Empty arms (e.g. a wolf's ranged weapon attack) remain genuinely empty.
        if lane.startswith("ranged") and not lane.endswith("aoe"):
            backup=[r for r in routes if r.access==Access() and r.reach>=60 and not r.deploy and r.loadout not in ("形态","独立物品")]
            if backup:
                best=max(backup,key=lambda r:engine.rough(r,targets()[sheet.lv,lane]))
                routes.append(best.variant(name="随身短弓",ledger="同一固定角色在六十尺的实际后备："+best.name))
        base[lane]=actor_origins.mark_origins(sheet.cls,sheet.lv,lane,routes)
    return base
