"""Re-use a verified subclass's individual spell and its riders using the copy's own inventory."""
import re
from .simulacrum_copy import CHOICES, CopyPlan, as_copy, combine_requirements, evaluation, known, requirements
from .simulacrum_sources import copy_budget
from ..model import spell_data


def _safe(event):
    # Only effects whose state can be independently distinguished from the
    # owner's survive. Clone gear, another summoned body or a paid spell feat
    # must never carry over as a free rider.
    return not (event.get("pet") or any(event.get(key) for key in
                ("tattoo","vorpal","shiningDice","burn","oneRollRider","orbDice","link","first",
                 "whenCrit","conditionalEdge","stun","newOwnerTurn","teamAttackAdvantage")))


def _convert(event):
    result=dict(event)
    if result.get("weapon"):result["weapon"]="copyWeapon"
    for k in ("studied","mastery","rollFloor","boostMissDie","rerollFirstMiss"):
        result.pop(k,None)
    if result.get("onceBonus"):
        old=result["onceBonus"] if isinstance(result["onceBonus"],list) else [result["onceBonus"]]
        result["onceBonus"]=[dict(r,key="拟像／"+str(r.get("key","附伤"))) if isinstance(r,dict) else
                             dict(key="拟像／附伤",flat=r) for r in old]
    return as_copy(result)


def subclass_spell_plans(cls,level,lane,spec,option,way,stage,base,free,target,*,accept_spells=None,choice_for=None):
    """A once-per-fight subclass cast. Subsequent rounds use real at-wills.

    Require an explicit slot label and known casting, not a mere name match for
    a gear/animal/conditionally equipped attack. Each shortlisted turn has one
    spell expenditure from this particular snapshot and mundane personal kit.
    """
    if spec is None:return []
    sig=spell_data(); sus=lane.endswith("sustained")
    stock=copy_budget(cls,level,spec,way,stage,sus)
    if not stock:return []
    accepted={}
    for r in base:
        if r.access.gear or r.access.allies or r.access.special or r.portable_area or r.deploy:continue
        if r.loadout not in ("施法","职业戏法","武器戏法","魔能爆","神术") or not r.turns[0]:continue
        condition=requirements(r)
        if set(filter(None,condition.split("+")))-CHOICES:continue  # personal position, mount and feat are not copied
        tr=r.turns[0]
        if not all(_safe(e) for e in tr) or any(tag in r.name for tag in ("法器","自制","超载","威仪","卷轴","法杖","恩惠")):continue
        m=re.search(r"[（(](\d)环[）)]",r.name)
        if not m:continue
        slot=int(m.group(1))
        if slot>stock[0]:continue
        cast={e.get("castSpell") for e in tr if e.get("castSpell") in sig and sig[e["castSpell"]][0]["level"]>0}
        if len(cast)!=1:continue
        name=next(iter(cast));obj=sig[name][0]
        if name in ("Lightning Ring","Spike Growth"):continue  # need an independent, funded physical schedule
        if not known(cls,spec,level,option,name) or slot<obj["level"]:continue
        if accept_spells is not None and not accept_spells(cast):continue
        if choice_for:
            actual=choice_for(cast)
            if actual is None:continue
            condition=combine_requirements(condition,actual)
            if condition is None:continue
        material=obj.get("components",{}).get("m")
        if isinstance(material,dict) and material.get("cost"):continue
        # The owner route may include a second (bonus) nonspell attack; this
        # named attack is provided by the subclass and retains its own dice.
        cp=[_convert(e) for e in tr]
        score=evaluation(cp,target)
        key=(r.reach>=60,r.access.build,condition)
        if key in accepted and accepted[key][0]>=score:continue
        filler=max((p for p in free if p.reach>=min(60,r.reach)),key=lambda p:evaluation(p.turns[0],target),default=None)
        n=3 if sus else 1
        turns=[cp]+[(filler.turns[0] if filler else [])]*(n-1)
        plan=CopyPlan(r.name,turns,r.reach if not filler or n==1 else min(r.reach,filler.reach),stage,(slot,),
                      name if r.conc else "","按同一子职已核实的主动施法及附伤，绑定副本库存的一枚实际法术位。",build=r.access.build,conditions=condition)
        accepted[key]=(score,plan)
    return [p for _,p in accepted.values()]
