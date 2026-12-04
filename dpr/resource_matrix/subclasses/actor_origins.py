"""Attribute actual damage sources and respect the owner's measured first turn."""
from ..model import proficiency


def changed(event, **values):
    if all(event.get(k)==v for k,v in values.items()):return event
    return dict(event,**values)


def first_die(event,sides,n=None):
    d=event.get("dice",())
    return bool(d and d[0][1]==sides and (n is None or d[0][0]==n))


def actor_mode(e):
    if e.get("selfForm") or e.get("ownerForm"):return "self"
    if not (e.get("deployedActor") or e.get("pet") or e.get("classCompanion") or e.get("simulacrumActor")):
        return "self"
    if e.get("ownTurn") or e.get("ownerTurnReaction") or e.get("ownerTurnTrigger") or e.get("simulacrumActor"):
        return "during"
    if "npcInitiative" in e:return "independent"
    return "after"


def correct_event(cls,level,r,turn_index,index,e):
    name=r.name
    if e.get("selfForm") or e.get("ownerForm"):
        return changed(e,selfForm=True)
    if "巨龙威仪药水·成年金龙" in name:
        return changed(e,selfForm=True)
    if (e.get("simulacrumActor") or "npcInitiative" in e or e.get("deployedActor") and
            (e.get("ownTurn") or e.get("ownerTurnReaction") or e.get("ownerTurnTrigger"))):
        return e

    if cls=="Artificer":
        # The source imposes an order on the holder's Magic action, not on all
        # spells whose translated title contains the word 'servant'.
        servant_save=(
            "仆从代喷龙息" in name and e["kind"]=="save" and e.get("half") and e.get("stat")=="dex"
            or "仆从储法腐蚀液" in name and e["kind"]=="save" and first_die(e,4)
            or "仆从四珠＋主人酸液" in name and e["kind"]=="save" and e.get("dc")==15 and first_die(e,6,11)
            or "储法物品·粉碎音波" in name and index==1 and e["kind"]=="save" and e.get("stat")=="con"
            or "T4" in name and "加速·火球珠" in name and e["kind"]=="save" and e.get("dc")==15 and first_die(e,6,8)
        )
        if servant_save:e=changed(e,deployedActor=True,pet=True)
        if e.get("classCompanion") and ("魔能炮台" in name or "双炮台" in name):
            # EFA p.16: the object projects the shot/flame during its maker's
            # bonus action. Force Ballista explicitly uses the maker's spell attack.
            if e["kind"]=="attack" and e.get("pet"):
                e=dict(e);del e["pet"]
            return changed(e,deployedActor=True,ownTurn=True)

    # Draconic Spirit includes an untagged printed 2d6 breath after its own
    # Rends in the old spell generator and some twin-spirit subclasses. The
    # sorcerer's own Dragon's Breath, and drinking a dragon potion, are distinct.
    if (any(label in name for label in ("龙类召唤术","龙灵双召","无专注龙类伙伴","龙类伙伴＋本人施法"))
            and e["kind"]=="save" and first_die(e,6,2) and e.get("stat")=="dex"
            and "castSpell" not in e):
        e=changed(e,pet=True,deployedActor=True)
    if "野火精魂" in name and e["kind"]=="save" and e.get("stat")=="dex":
        # Initial appearance is the Druid's Wild Shape action and no spirit
        # attack. Fiery Teleportation is the spirit's later action.
        if e.get("flat")==proficiency(level) and first_die(e,6,1) and not e.get("half"):
            e=changed(e,pet=True,deployedActor=True)
        elif (("野火精魂·显现" in name or ("野火精魂（冷启）" in name and turn_index==0 and index==0))
              and first_die(e,6,2) and not e.get("half")):
            e=changed(e,deployedActor=True,ownerTurnTrigger=True)

    if not (e.get("pet") or e.get("classCompanion") or e.get("deployedActor")):
        return e
    if e.get("ownTurn") or e.get("ownerTurnReaction") or e.get("ownerTurnTrigger"):
        return changed(e,deployedActor=True)

    pet_attack=e["kind"]=="attack" and e.get("pet")
    familiar=pet_attack and first_die(e,8,1) and (
        "Battle Familiar" in name or "战斗魔宠" in name or "战斗魔宠" in r.ledger
    )
    if familiar:
        e=changed(e,deployedActor=True,npcInitiative=3,ownerInitiative=2)
        if turn_index==0 and "Battle Familiar·当战召唤" in name and e.get("triggerChance")==.5:
            e=dict(e,npcCold=True);del e["triggerChance"]
        return e
    if pet_attack and (any(x in name for x in ("六骷髅","满额维持亡灵群","骷髅小队"))):
        return changed(e,deployedActor=True,npcInitiative=3,ownerInitiative=2)
    if pet_attack and "忠诚召唤·四头巨麋" in name:
        return changed(e,deployedActor=True,npcInitiative=3,ownerInitiative=2)
    if "高等恶魔召唤术" in name and "首道命令" in name:
        # This special lower-bound plan intentionally schedules the single
        # guaranteed turn by R2 and never claims extra attack rounds on a save.
        return changed(e,deployedActor=True)
    return changed(e,deployedActor=True)


def after_owner(row):
    # Multiple actual owner turns can be concatenated by a higher-level feature.
    # An explicit boundary cannot be crossed by reordering a previous segment.
    cuts=[0,*[i for i,e in enumerate(row) if i and e.get("newOwnerTurn")],len(row)]
    out=[]
    for start,end in zip(cuts,cuts[1:]):
        group=row[start:end]
        out.extend(e for e in group if actor_mode(e)!="after")
        out.extend(e for e in group if actor_mode(e)=="after")
    return out


def mark_origins(cls,level,lane,routes):
    """Preserve explicit same-turn triggers, classify mixed turns, drop off-turn bursts.

    A caster's emanation, a patch of terrain, Fathomless's tentacle, Bigby's
    Hand and Valor's CME turret do not take independent turns. They remain
    body spells. A creature holding a storage item uses its own action.
    """
    result=[]
    for r in routes:
        turns=[];modified=False
        for i,raw in enumerate(r.turns):
            row=[correct_event(cls,level,r,i,k,e) for k,e in enumerate(raw)]
            if lane.endswith("burst"):
                row=[e for e in row if actor_mode(e) in ("self","during")]
            elif len(r.turns)>1:
                # Independent initiative will be interleaved by simulate.mjs.
                # Spell summons, animated objects and the EFA servant act only
                # after the complete owner turn, including its bonus action.
                if any(actor_mode(e)=="after" for e in row):
                    row=after_owner(row)
            turns.append(row)
            if len(row)!=len(raw) or any(a is not b for a,b in zip(row,raw)):
                modified=True
        result.append(r.variant(turns=turns) if modified else r)
    return result
