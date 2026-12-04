"""Neutral, replaceable career shares for two books whose alternatives cannot coexist."""
from fractions import Fraction
from functools import cache
import re

CUISINE="Bard/College of Cuisine/HelianasGuidetoMonsterHunting"
BIOMANCY="Wizard/School of Biomancy/HelianasGuidetoMonsterHunting"
CAPSULE="biomancy_capsule_ready"
BANKED="biomancy_capsule_reserved"

# Ordered loans of a real fixed spell choice. All of the first five have
# printed spell level <=3, which a 6th-level Bard can know.
PATISSIER=(("Shield",1),("Fireball",3),("Counterspell",3),("Spirit Guardians",3),("Absorb Elements",1),
           ("Haste",3),("Revivify",3),("Web",2),("Find Familiar",1),("Pass without Trace",2))

@cache
def _at_six(variant,branch,mode,invest,paid,related):
    from .store import legacy_imports
    legacy_imports()
    from characters import cards
    from .cards import branch_sheet
    fixed=[c for _,c in cards(CUISINE,6,related) if (c.variant,c.branch,c.mode,c.invest,getattr(c,"paid",""))==
           (variant,branch,mode,invest,paid)]
    if not fixed:raise ValueError(("the 6th-level fixed acquisition has no matching original chef",variant,branch,mode,invest,paid))
    known=[]
    for c in fixed:
        selected=set(branch_sheet(c).known)
        if c.feat_at and c.feat_at<=6:
            from dpr.resource_matrix.subclasses.resources import EVOCATION
            sheet=branch_sheet(c)
            selected.update(n for n in EVOCATION if n in sheet.spells and sheet.spells[n]["level"]<=3)
        known.append(frozenset(selected))
    if len(set(known))!=1:raise ValueError(("one later chef has distinct source histories at level six",variant,branch,mode,invest,paid))
    return known[0]

def at_acquisition(person):
    if person.key!=CUISINE or person.lv<6:return frozenset()
    # A future 8th/12th/16th-level purchase cannot retroactively replace one
    # of the two spell selections made when the specialization was acquired.
    v=re.sub(r"·塑能(\d+)",lambda m:m.group(0) if int(m.group(1))<=6 else "",person.variant)
    return _at_six(v,person.branch,person.mode,person.invest,getattr(person,"paid",""),person.related)

def selected_sheet(factory,person,label,extras):
    base=factory(person)
    if not label:return base
    from functools import cached_property
    class FixedPrintedOption(type(base)):
        @property
        def printed_choice(self):return label
        @property
        def granted_book_spells(self):return extras
        @cached_property
        def known(self):return super().known|set(extras)
    return FixedPrintedOption(base.person,base.career,base.snapshot,base.selective)

def variants(identity,level,known=()):
    if identity==CUISINE and level>=6:
        names={s.casefold() for s in known};cap=min(9,(level+1)//2)
        extras=tuple(n for n,r in PATISSIER if r<=cap and n.casefold() not in names)[:2]
        if len(extras)!=2:raise ValueError("the chosen chef needs two identifiable legal spells not already known")
        return (("Slow Cooking",Fraction(1,3),()),("Fast Food",Fraction(1,3),()),("Patissier",Fraction(1,3),extras))
    if identity==BIOMANCY and level>=14:
        return (("Brutish",Fraction(1,2),()),("Swift",Fraction(1,2),()))
    return (("",Fraction(1),()),)

def design():
    return {"cuisine":{"from_level":6,"once_per_career":True,"weights":{"Slow Cooking":"1/3","Fast Food":"1/3","Patissier":"1/3"},
             "spell_order":[list(i) for i in PATISSIER],"selection_level":6,"later_spell_acquisitions_reopen_the_choice":False,
             "patissier_recovery":"标准两场DPR中间没有短休。场景确有短休、已经花掉可恢复的1–5环位与一颗激励时才结算回收。",
             "basis":"项目中立先验，目前没有实测玩家采用率。Slow持中甲和盾；Fast的两击用不受装填限制的武器。"},
           "biomancy":{"from_level":14,"change_on_new_preparation":True,"weights_conditional_on_preparation":{"Brutish":"1/2","Swift":"1/2"},
             "material_time_minutes":60,"can_prepare_during_rest":True,"activation":"one bonus action","duration_minutes":1,
             "after_expiration":"one Exhaustion level and no movement or actions until after the end of the user's next turn",
             "generic_dpr":{"explicit_one_hour_opening_windows":2,"generic_opening_windows":4,"intervening_one_hour_rests":0,
                        "reference_fights":2,"ordinary_fight_ready":"1/4","either_fight_if_deliberately_reserved":"1/2",
                        "ordinary_policy":"两场比较同一目标与预算。第一场用普通动作，把现有胶囊留到第二场（仍须优于普通后备）；这条可兑现的两战路线不会让第一场攻击预支第二场的力竭。提前发动的实际五日情景另按随后的力竭、行动空窗和库存记账。",
                        "known_preexisting_capsule_sensitivity":{"ordinary":"1/2","either_key_fight":"1"},
                        "neither_previous_inventory_nor_preparation":{"ordinary":"0","key_fight":"0"}},
             "basis":"项目中立先验。目前没有实测玩家采用率。两型互斥。没有制备窗口或已储存胶囊时，两列都用普通动作。"}}

def capsule_scopes(sheet,scopes):
    if sheet.key!=BIOMANCY or sheet.lv<14:return scopes
    from dpr.area_conditions import PreparedScopes
    tables={}
    for view,portfolio in scopes.items():
        # The two ordinary test fights have no intervening one-hour rest.
        # Short/long-rest briefing have the creation window, cold/12 minutes
        # do not. The rich-preplanned bound can deliberately bring an
        # already stored capsule of the one fixed type.
        start=1. if view=="extreme" else .5
        possibilities=((frozenset(),1-start),(frozenset((CAPSULE,)),start/2),(frozenset((BANKED,)),start/2))
        tables[view]={scope|tag:p*q for scope,p in portfolio.items() for tag,q in possibilities if q}
    return PreparedScopes(tables,*scopes.owner) if hasattr(scopes,"owner") else tables

def reweight_actual_profiles(rows,desired):
    """Expand a type-level preference into complete, already signed fixed characters."""
    from math import fsum
    from .query import weighted_parts
    groups={}
    for r in rows:
        profile=r["profile"];value=float(r["weight"])
        if "|printed=" not in profile:raise ValueError(("this is not a source-split fixed character",profile))
        groups.setdefault(profile.rsplit("|printed=",1)[1],[]).append((profile,value))
    wanted={k:float(v) for k,v in desired.items()};weighted_parts(wanted,groups)
    return {k:wanted.get(name,0.)*w/fsum(v for _,v in items) for name,items in groups.items() for k,w in items}

def choice_outcomes(source_dir,identity,level,lane,*,shelf="same",edition=None,desired=None):
    from collections import defaultdict
    from contextlib import closing
    from math import fsum
    from pathlib import Path
    from .assignment import policy
    from .query import NeedsReplay
    from .store import connection,get_meta,identity_id,unpack
    from .source_revision import needed,proven
    if identity not in (CUISINE,BIOMANCY):raise KeyError(identity)
    with closing(connection(Path(source_dir)/"damage.sqlite3")) as db:
        ed=edition or get_meta(db,"authoritative_dpr_edition") or policy()["edition"]
        who=identity_id(db,identity,shelf);cell=db.execute("SELECT id FROM cell WHERE who=? AND level=? AND lane=?",(who,level,lane)).fetchone()
        if not cell or not db.execute("SELECT 1 FROM current_cell WHERE edition=? AND cell=?",(ed,cell[0])).fetchone():
            raise NeedsReplay(("printed choice outcomes pending",identity,level,lane))
        rule=needed(identity,level)
        if rule and not proven(db,ed,cell[0],rule):raise NeedsReplay(("the earlier source did not yet split these fixed choices",identity,level,lane))
        rows=list(db.execute("""SELECT f.profile,f.weight,f.measurement,v.body FROM current_fixed f JOIN current_value v ON v.measurement=f.measurement
            WHERE f.who=? AND f.level=? AND f.lane=? AND f.edition=? ORDER BY f.profile""",(who,level,lane,ed)))
        groups=defaultdict(list)
        for r in rows:
            label=r["profile"].rsplit("|printed=",1)[1] if "|printed=" in r["profile"] else "ordinary"
            value=unpack(r["body"]);groups[label].append((float(r["weight"]),value,r["measurement"]))
        weights=reweight_actual_profiles(rows,desired) if desired is not None else {r["profile"]:float(r["weight"]) for r in rows}
        actual={}
        for label,fixed in groups.items():
            w=fsum(x[0] for x in fixed)
            actual[label]={"registered_share":w,"N":fsum(p*v["N"]["attributed"] for p,v,k in fixed)/w,
                           "own":fsum(p*v["own"]["attributed"] for p,v,k in fixed)/w,
                           "central":fsum(p*v["base"] for p,v,k in fixed)/w,
                           "deployed":fsum(p*v["unit"] for p,v,k in fixed)/w,"measurements":[k for p,v,k in fixed]}
        return {"identity":identity,"level":level,"lane":lane,"shelf":shelf,"edition":ed,"groups":actual,"replay_profile_weights":weights,
                "weight_basis":"项目可重权先验，未据此推断玩家选择率。"}

def observed_windows(folder):
    """Independent field-day exposure, retaining the correct denominators and missing comparisons."""
    from pathlib import Path
    import hashlib,json
    root=Path(folder);file=root/"function-biomancy-windows.json"
    expected="8847b7587fec868118b7c96e9e0e4207c3ddbe820c4333f97c12a565972723a0"
    if not file.is_file():
        saved=json.loads((root/"damage-biomancy-observed.json").read_bytes())
        if saved.get("sha256")!=expected:raise ValueError("unexpected field observation revision")
        return saved
    raw=file.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError("the signed five-day capsule ledger changed")
    doc=json.loads(raw);result={}
    for name in ("T3","T4",*(f"level.{n}" for n in range(14,21))):
        v=doc["observations"][name]
        first=v["first_ready"],v["first"];later=v["next_ready"],v["next"];refill=v["made_again"],v["following_previous_use"]
        weighted=sum((first[0],later[0])),sum((first[1],later[1]))
        result[name]={k:{"ready":a,"eligible_observations":b,"share":a/b if b else None} for k,(a,b) in
                      (("first_combat",first),("later_combat",later),("actual_combat_entries",weighted),("rebuilt_after_prior_use",refill))}
    return {"source":file.name,"sha256":expected,"observed":result,"interpretation":doc["interpretation"],
            "ordinary_two_fight_policy":design()["biomancy"]["generic_dpr"]}

def freeze_observed(root):
    from pathlib import Path
    import json
    from .handoff import atomic
    root=Path(root);result=observed_windows(root);atomic(root/"damage-biomancy-observed.json",json.dumps(result,ensure_ascii=False,indent=2).encode())
    return result
