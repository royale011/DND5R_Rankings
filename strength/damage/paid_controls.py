"""Cost the four published control preparations at their actual class feat/background opportunities."""
from __future__ import annotations
from dataclasses import fields,replace
from .cards import all_builds
from .store import legacy_imports


def funded(key,level,shelf="same",only=None):
    legacy_imports()
    from library import catalogue
    from .published import branches
    cls=key.removesuffix(" [已付款本职]")
    if cls not in ("Bard","Fighter","Ranger","Rogue") or key==cls:raise ValueError(key)
    # Below level 4 the three combatants cannot pay for Tactical Combatant.
    # Fey Pact changes two non-damage cantrips, training, and a skill reroll.
    # None of these are a weapon/save/HP event in a registered combat portfolio.
    if level<4 and cls!="Bard" or cls=="Bard":
        from .cards import official
        for card in official(cls,level,only):
            data={**card.choices,"comparison_identity":key,"fee":"Fey Pact background" if cls=="Bard" else "unavailable before level 4",
                  "equivalence":"same completed damage and resource menu; purchased checks have no printed damage or attack/save reroll"}
            yield replace(card,choices=data)
        return
    s=catalogue()[0][cls]
    yield from branches(s,level,shelf,only,paid_parent=True)


def original_card(paid):
    from characters import PublishedCard
    return PublishedCard(**{f.name:getattr(paid,f.name) for f in fields(PublishedCard)})


def paid_ability_cost(ports,sheet):
    """Only the class's printed four-level expenditure is repriced; always keep both candidate timelines."""
    p=sheet.person
    if getattr(p,"paid","")!="Tactical Combatant":return ports
    clean=original_card(p)
    mods={k:p.stat(k)-clean.stat(k) for k in ("str","dex","con","int","wis","cha")}
    if not any(mods.values()):return ports
    cast_stat={"Ranger":"wis","Rogue":"int","Fighter":"int"}.get(p.cls,"int")
    result={}
    for lane,group in ports.items():
        seq=[]
        for r in group:
            turns=[]
            for turn in r.turns:
                wanted=[]
                for e in turn:
                    if not any(e.get(k) for k in ("pet","deployedActor","simulacrumActor","selfForm","ownerForm")):
                        if e.get("kind")=="attack" and e.get("weapon"):
                            attr=e.get("attackAbility") or ("dex" if lane.startswith("ranged") and "投掷" not in r.name else "str")
                            delta=mods.get(attr,0)
                            if delta:
                                e=dict(e,bonus=e["bonus"]+delta,flat=e.get("flat",0)+(delta if e.get("usesAbilityDamage",True) else 0))
                        elif e.get("kind")=="save" and e.get("castSpell") and mods.get(cast_stat):
                            e=dict(e,dc=e["dc"]+mods[cast_stat])
                    wanted.append(e)
                turns.append(wanted)
            seq.append(r.variant(turns=turns) if turns!=r.turns else r)
        result[lane]=seq
    return result
