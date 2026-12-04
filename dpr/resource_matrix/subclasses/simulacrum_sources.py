"""Spell access, prep windows and consumable inventory for a single simulacrum."""
from ..model import slots

FULL={"Bard","Cleric","Druid","Sorcerer","Wizard"}
THREE={"Arcane Trickster","Warrior of the Mystic Arts","Eldritch Knight"}
SCHOOL={"Artificer","Bard","Sorcerer","Warlock","Wizard"}
HALF={"Artificer","Paladin","Ranger"}


def subclass_name(spec):
    return spec.name if spec is not None else ""


def key_class(cls,spec):
    return "EldritchKnight" if cls=="EldritchKnight" or subclass_name(spec) in THREE else cls


def sim_boon_weight(cls,level,spec=None,variant="base"):
    """Share of eligible level-19 build choices: one Illusion boon/Signature spell."""
    if level<19 or cls=="ValorTurret":return 0.
    name=subclass_name(spec)
    if cls=="EldritchKnight" or name in THREE:
        # Third casters explicitly draw their entire casting list from Wizard/Sorcerer.
        return .14 if name=="Warrior of the Mystic Arts" else .17 if name=="Arcane Trickster" else .18
    choose={"Artificer":.15,"Bard":.035,"Cleric":.14,"Druid":.18,"Paladin":.14,"Ranger":.16,
            "Sorcerer":.045,"Warlock":.16,"Wizard":.025}.get(cls,0.)
    if name=="Arcana Domain":choose=.035
    if name=="The Genie":choose=.07
    if cls in SCHOOL or not choose:return choose
    # A Ravnica guild spell list or EFA Dragonmark feat gives a documented
    # 1st-level Illusion on this class list. A subclass's always-prepared spell
    # counts as a class spell for its owner; "appears on your class's spell
    # list" is narrower. The cohort using the permissive ruling is separate.
    if variant in ("loose","permissive","wide_rote"):return choose
    legal_origin=.09 if cls in ("Paladin","Ranger") else .12
    return choose*legal_origin


def methods(cls,level,spec,option):
    """Routes for the primary benchmark; the fixed Bard16 turret keeps its spells."""
    if "+simulacrum" in option and "+overload" in option:raise ValueError("同一个19级恩惠位不能领取两个恩惠")
    name=subclass_name(spec)
    paid=(cls in ("Wizard","Bard") and level>=13) or (name=="Arcana Domain" and level>=17)
    wish=(cls in ("Wizard","Sorcerer","Bard") or name in ("The Genie","Arcana Domain")) and level>=17
    result=[]
    if paid:result.append("spell")
    if "+simulacrum" in option and sim_boon_weight(cls,level,spec)>0:result.append("boon")
    if wish:result.append("wish")
    if cls=="Cleric" and level==20:result.append("intervention")
    if name=="Thief" and level>=13:result.extend(("scroll","wish_scroll"))
    return tuple(result)


# Explicit opportunity assumptions, not drop rates or observed player percentages.
# Paid access = availability of the actual spell × ruby × a twelve-hour quiet
# period. Wish branches are conditional fallback production if no paid copy
# already exists. Half HP and its survival probability belong to overall combat performance.
def sim_deployment_weight(cls,level,spec,option,variant="base"):
    ways=methods(cls,level,spec,option)
    if not ways:return 0.
    name=subclass_name(spec)
    rare=variant in ("scarce","poor");rich=variant in ("rich","plentiful")
    market=(.45 if level<17 else .62 if level<19 else .70) * (.52 if rare else 1.32 if rich else 1.)
    downtime=(.48 if level<17 else .56)*(.75 if rare else 1.25 if rich else 1.)
    prepared=1. if "boon" in ways else (.68 if cls=="Wizard" else .36 if cls=="Bard" else .43) if "spell" in ways else 0.
    live=prepared*min(.95,market)*min(.90,downtime)
    wish_prepared=.83 if cls in ("Wizard","Sorcerer") else .63 if cls=="Bard" else .60 if name=="The Genie" else .53
    commit=(.33 if rare else .67 if rich else .50)
    if "wish" in ways:live+=(1-live)*wish_prepared*commit
    if "intervention" in ways:
        # Mean cooldown five rests; a surviving earlier creation can span the
        # lockout. This is a commitment rate, not a fresh Wish every encounter.
        live+=(1-live)*(.15 if rare else .40 if rich else .27)
    if "scroll" in ways and variant!="own_only":
        # Availability of a specific very rare L7 or legendary L9 consumable;
        # a thief with INT 14+ and Arcana expertise can clear the DC17 threshold
        # with Reliable Talent. The scroll still must actually be supplied.
        live+=(1-live)*(.025 if rare else .12 if rich else .06)
    return live


def snapshot(cls,level,spec,way):
    """Fresh copy's actual slots immediately after producing it from itself."""
    parent=key_class(cls,spec)
    if parent=="ValorTurret":return ()
    remaining=list(slots(parent,level))
    expense=7 if way=="spell" else 9 if way=="wish" and cls!="Warlock" else 0
    if expense:
        valid=[s for s in remaining if s>=expense]
        if not valid:raise ValueError((cls,level,way,"no manufacturing slot"))
        remaining.remove(min(valid))
    return tuple(sorted(remaining,reverse=True))


def copy_budget(cls,level,spec,way,stage,repeat):
    stock=list(snapshot(cls,level,spec,way))
    if stage=="empty":return ()
    if stage=="used" and stock:
        # One earlier high-slot encounter. Its top slot is actually removed.
        stock.pop(0)
    return tuple(stock[1::2] if repeat else stock)
