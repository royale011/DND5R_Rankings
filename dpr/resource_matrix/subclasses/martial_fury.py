"""WoW p.45 optional Monk progression for 怒雷破 (Fists of Fury).

DEX 17 and WIS 16 satisfy both prerequisites. The fourth-level feat raises DEX
to 18; the eighth-level ASI reaches 20. Nick returns at level 12 (Weapon
Master), two-weapon fighting at 16; this progression does not have Dual
Wielder or Elven Accuracy. Every route below is conditional on *selecting*
this feat; the caller supplies its adoption weight.
"""
from dataclasses import replace

def clean(pool):
    return [[n,face,max(2,rest[0] if rest else 1)] for n,face,*rest in pool]


def qualify(event, *, melee, light=False, fist=False):
    if event.get("kind")!="attack" or event.get("pet"):
        return event
    e=dict(event)
    # No feat slot remains for the benchmark's independent elven reroll.
    if e.get("elf"):
        e["elf"]=False
    if melee:
        e["furyMelee"]=True
    if fist:
        e["furyCombo"]=True
    if fist or light:
        e["furyClean"]=True
        for field in ("dice","first","oneRollRider"):
            if e.get(field):e[field]=clean(e[field])
        if e.get("onceBonus"):
            old=e["onceBonus"] if isinstance(e["onceBonus"],list) else [e["onceBonus"]]
            e["onceBonus"]=[dict(r,dice=clean(r.get("dice",[]))) if isinstance(r,dict) and r.get("crit",True)
                            else r for r in old]
    return e


def routine_turn(route, turn, level, near, bare=False):
    dagger="匕首／徒手" in route.loadout
    # 20th-level carryover encodes its Elven Accuracy and Nick history inside
    # otherwise ordinary attack events. Check the events rather than their labels.
    off=0
    result=[]
    for event in turn:
        kind=event.get("weapon")
        if dagger and kind=="off":
            off+=1
            if bare or off>1 or level<12:continue
        if dagger and not route.access.gear and kind=="main" and bare and near and event.get("kind")=="attack" and not event.get("cantrip"):
            event=dict(event,weapon="unarmed")
            kind="unarmed"
        elif dagger and not route.access.gear and kind=="main" and near and not bare and level>=12:
            # One drawn light weapon plus a different Nick weapon suffices for
            # the Light property. Other ordinary Attack-action strikes may
            # instead be unarmed. Don't turn the named weapon cantrip into a fist.
            already_light=any(e.get("weapon")=="main" for e in result)
            if already_light and not event.get("cantrip"):
                event=dict(event,weapon="unarmed");kind="unarmed"
        fist=kind=="unarmed"
        is_light=(dagger and kind in ("main","off")) or (kind=="main" and route.loadout=="主武器／插件／刺青")
        if "剑圣" in route.name and kind=="main":
            # The audited Kensei choices are specifically longsword and longbow.
            is_light=False
        melee=bool(near and kind)
        result.append(qualify(event,melee=melee,light=is_light,fist=fist))
    return result


def fury_routes(level,lane,base):
    """All routes on the feat-selected branch, after removing displaced options."""
    if level<4:return list(base)
    near=lane.startswith("close")
    out=[]
    for r in base:
        tr=[routine_turn(r,t,level,near) for t in r.turns]
        if tr==r.turns:
            out.append(r)
        else:
            out.append(replace(r,turns=tr,name="怒雷破／"+r.name if r.name!="随身短弓" else r.name,
                               ledger=r.ledger+" 怒雷破：逐目标累计同回合近战命中，只有徒手打击吃连打。"))
        if near and not r.access.gear and "匕首／徒手" in r.loadout and "一拳换术士戏法" not in r.name:
            unarmed=[routine_turn(r,t,level,near,bare=True) for t in r.turns]
            if unarmed!=tr:
                out.append(replace(r,turns=unarmed,name="怒雷破·全徒手／"+r.name,
                                   ledger=r.ledger+" 主动攻击改徒手，不能同时获得Nick。"))
    return out
