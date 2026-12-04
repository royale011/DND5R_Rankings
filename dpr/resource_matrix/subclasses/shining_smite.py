"""Self-supplied XPHB Shining Smite. The external caster is priced separately.

The first qualifying hit supplies both the casting trigger and the only spell
damage. Later attack rolls use the mark, including a companion's actual attack.
Pairs ending ［近投］ / ［长投］ share a build and all resources. The second
member is the 60-foot fallback, with longThrowDisadv on actual thrown weapons.
"""
from dataclasses import dataclass, replace
from functools import lru_cache

from ..model import Access, Route, attack, auto, budget, cantrip, dice, primary, proficiency, read


@lru_cache(None)
def _sources():
    entry=read("generated/gendata-spell-source-lookup.json")["xphb"]["shining smite"]
    ordinary=set(entry["class"]["XPHB"])
    heroes=set(entry["class"]["WoW"])
    subclasses={(cls,short) for classes in entry["subclass"].values()
                for cls,editions in classes.items() for subs in editions.values() for short in subs}
    return ordinary,heroes,subclasses


def _gets_spell(cls,spec):
    ordinary,heroes,subclasses=_sources()
    if spec and getattr(spec,"file_class",None) in ("deathknight","demonhunter"):
        hero="Death Knight" if spec.file_class=="deathknight" else "Demon Hunter"
        return hero in heroes
    return cls in ordinary or bool(spec and (cls,spec.short) in subclasses)


@dataclass(frozen=True)
class Weapons:
    name: str
    loadout: str
    reach: int
    attacks: tuple
    optional_bonus: tuple=()
    # Letting the steel defender act uses its own action and exactly one command.
    defender: bool=False


def _weapons(cls, lv, near, long=False):
    mod,pb=primary(lv),proficiency(lv)
    ways=[]
    n=1+int(lv>=5)
    reach=5 if near else 120 if long else 20
    throw={"longThrowDisadv":True} if not near and long else {}
    if cls=="Paladin":
        # Radiant Strikes specifies a Melee weapon or Unarmed Strike. It also
        # works on a thrown melee weapon. Different axes do not share an enchant.
        rider=dice(1,8) if lv>=11 else []
        main=attack(dice(1,6)+rider,mod,pb+mod,weapon="main" if near else "thrown",mastery="vex",**throw)
        nick=attack(dice(1,6 if near else 4)+rider,mod,pb+mod,weapon="off" if near else "thrown",**throw)
        extra=dict(main,weapon="off" if near else "thrown")
        ways.append(Weapons("轻武器与Nick","双持",reach,(main,)*n+(nick,), (extra,) if lv>=4 else ()))
        if near:
            main=attack(dice(1,10)+rider,mod+(pb if lv>=4 else 0),pb+mod,weapon="main",graze=mod)
            end=attack(dice(1,4)+rider,mod,pb+mod,weapon="main")
            if lv<12:end=dict(main,flat=mod,whenCrit=True)
            ways.append(Weapons("长柄重武器","长柄/重武器",10,(main,)*n,(end,) if lv>=4 else ()))
        else:
            # A javelin is a Melee weapon. The d6 costs neither Nick nor a bonus
            # action and its 30/120 range is valid on both measuring endpoints.
            javelin=attack(dice(1,6)+rider,mod,pb+mod,weapon="thrown",**throw)
            ways.append(Weapons("标枪","投掷",120 if long else 30,(javelin,)*n))
    elif cls=="Artificer":
        # Battle Ready: only a magic weapon may substitute INT. A conjured
        # returning weapon is +1, including at level ten (separate +2 melee kit).
        plus=(1+int(lv>=10)) if near else 1
        die=10 if near else 6
        weapon=attack(dice(1,die),mod+plus,pb+mod+plus,weapon="main",**throw)
        pet=attack(dice(1,8),2+mod,pb+mod,pet=True,classCompanion=True,ownTurn=True)
        # Steel defender has a 40 ft. walk plus a 5 ft. melee reach. It cannot
        # get from its owner's side to a 60 ft. target and attack this first turn.
        bonus=(pet,) if not long else ()
        ways.append(Weapons("魔法武器与钢铁守卫","特制武器",10 if near else 120 if long else 30,
                            (weapon,)*n,bonus,defender=True))
    elif cls=="Warlock":
        if near:
            # Same CHA/STR13/GWM progression as the existing pact polearm case.
            ability=3+int(lv>=8)+int(lv>=12)
            w=attack(dice(1,10),ability+1+(pb if lv>=4 else 0),pb+ability+1,weapon="main")
            if lv>=9:w=dict(w,first=dice(1,6))
            stick=attack(dice(1,4),ability+1,pb+ability+1,weapon="main")
            ways.append(Weapons("契约长柄","契刃",10,(w,)*(n+int(lv>=12)),(stick,) if lv>=16 else ()))
        else:
            # True Strike uses CHA on the first, nonreturning dagger. Eldritch
            # Blast on later turns does not require the original dagger back.
            blade=attack(dice(1,4)+dice(cantrip(lv)-1,6),mod,pb+mod,weapon="thrown",cantrip=True,
                         castSpell="True Strike",**throw)
            ways.append(Weapons("克敌先机投匕","武器戏法",60 if long else 20,(blade,)))
    return ways


def _mark(event,rank):
    return dict(event,shiningDice=dice(rank,6))


def _add_favor(effects):
    return [dict(e,dice=e["dice"]+dice(1,4)) if e.get("weapon") and not e.get("pet") else e
            for e in effects]


def _ordinary(weapons,cls,lv,i):
    if cls=="Warlock" and weapons.loadout=="武器戏法" and i:
        return [attack(dice(1,10),primary(lv),primary(lv)+proficiency(lv),count=cantrip(lv),
                       cantrip=True,castSpell="Eldritch Blast")]
    return list(weapons.attacks)


def _core(cls,lv,gear,rank,nturn,mode,others,window):
    turns=[]
    for i in range(nturn):
        tr=_ordinary(gear,cls,lv,i)
        bonus=list(gear.optional_bonus)
        # An unassisted defender initially 60 feet away can cover the remaining
        # distance and reach the target on round 2 under the fixed formation.
        if gear.defender and not bonus and nturn==3 and i:
            mod=primary(lv)
            bonus=[attack(dice(1,8),2+mod,proficiency(lv)+mod,pet=True,classCompanion=True,ownTurn=True)]
        weapon_only=all(e.get("weapon") and not e.get("pet") for e in tr)
        if mode=="神恩先备" or mode=="后续神恩" and i or mode=="神恩先行":
            tr=_add_favor(tr)
            bonus=_add_favor(bonus)
        if mode=="后续神恩" and i==1:
            turns.append(tr)  # bonus action cast Divine Favor regardless of previous hits
            continue
        if mode=="神恩先行" and i==0:
            turns.append(tr)
            continue
        if mode=="次轮至圣斩" and i:
            slot=others[i-1] if i<=len(others) else 0
            if slot and weapon_only:
                tr=[dict(e,onceBonus=dict(dice=dice(slot+1,8),key="此次至圣斩",crit=True),
                         shiningFollowupSpell="Divine Smite") for e in tr]
                turns.append(tr)
                continue
        can_cast=weapon_only and not (mode=="后续神恩" and i) and not (mode=="次轮至圣斩" and i)
        if mode=="守卫替一击" and can_cast and bonus:
            # Last attack commands the defender, so can never trigger a spell
            # requiring the artificer to hit. Cannot command its action twice.
            tr=tr[:-1]
        if can_cast:tr=[_mark(e,rank) for e in tr]
        if mode=="守卫替一击" and can_cast and bonus:
            tr+=bonus
            turns.append(tr)
            continue
        if not can_cast:
            turns.append(tr+bonus)
            continue
        # If the spell was already active at the start, the owner's BA remains.
        # If every qualifying hit just missed, a BA attack may still be made,
        # but this last attack cannot also cast the BA spell that turn.
        if bonus:
            tr=[auto([],0,ifShining=True,onAttempt="之前已点亮"),*tr,
                *[dict(e,ifChanceFlag="之前已点亮") for e in bonus],
                *[dict(e,ifNotShining=True) for e in bonus]]
        turns.append(tr)
    if window=="ongoing":
        # The conditional comparison pays the prior attack (including damage)
        # against the same creature. Counters reset at the real new owner turn.
        before=[dict(_mark(e,rank),markOnly=True) for e in gear.attacks]
        before+= [auto([],0,newOwnerTurn=True)]
        turns[0]=before+turns[0]
    return turns


def _sheet_weapons(routes,near,far):
    """Use the attacks, mastery and usable BA of this paid weapon sheet."""
    seen=set()
    for row in routes:
        if not near:
            if row.loadout not in ("双持","投掷","单手盾") or (row.reach>=60)!=far:continue
        if row.access!=Access() or not row.turns:continue
        turn=row.turns[0]
        if not turn or any(e.get("kind")!="attack" or not e.get("weapon") or e.get("pet") for e in turn):continue
        main=tuple(e for e in turn if e.get("actionEconomy")!="bonus" and not e.get("whenCrit"))
        bonus=tuple(e for e in turn if e.get("actionEconomy")=="bonus" or e.get("whenCrit"))
        if not main:continue
        key=(row.loadout,row.reach,repr(main),repr(bonus))
        if key in seen:continue
        seen.add(key)
        name=row.name.replace("［近投］","").replace("［长投］","")
        yield Weapons(name,row.loadout,row.reach,main,bonus)


def self_shining(cls,level,lane,spec=None,*,fixed_weapons=None):
    """Return only additional routes. Ordinary characters retain all alternatives."""
    if lane.endswith("aoe") or not _gets_spell(cls,spec):return []
    sustain=lane.endswith("sustained")
    near=lane.startswith("close")
    nturn=3 if sustain else 1
    out=[]
    for spend in (0,1):
        pool=budget(cls,level,sustain or not spend)
        eligible=[r for r in pool if r>=2]
        if not eligible:continue
        for far in ((False,) if near else (False,True)):
            suffix="" if near else "［长投］" if far else "［近投］"
            choices=_weapons(cls,level,near,far) if fixed_weapons is None else _sheet_weapons(fixed_weapons,near,far)
            for gear in choices:
                ranks=sorted({min(eligible),max(eligible)})
                for rank in ranks:
                    remaining=list(pool)
                    remaining.remove(rank)
                    modes=[("保留附赠","cold")]
                    if cls=="Paladin" and remaining:
                        modes.append(("神恩先备","warn"))
                        if sustain:
                            modes.extend((("后续神恩","cold"),("神恩先行","cold"),("次轮至圣斩","cold")))
                    if gear.defender:modes.append(("守卫替一击","cold"))
                    if not sustain and rank==max(eligible):modes.append(("保留附赠","ongoing"))
                    for mode,window in modes:
                        tr=_core(cls,level,gear,rank,nturn,mode,remaining,window)
                        tag="·同目标前轮已交战" if window=="ongoing" else "·战前神恩" if window=="warn" else ""
                        label=f"闪耀斩·{gear.name}·{rank}环·{mode}{tag}{suffix}"
                        note=(f"XPHB 316。首个本人近战武器／徒手命中才花附赠和{rank}环位，实际命中的同一目标在剩余一分钟内给后续攻击优势。"
                              "两场按实存位配对。上限路线的伙伴伤害按自己的行动授权。")
                        if far:note+=" 60尺投掷超正常射程，受照后优劣抵消。"
                        if window=="ongoing":note+=" 此敌此前已经被尝试攻击，前次伤害从剩余HP扣除，不计本次输出；此条只入条件续战窗口。"
                        if "神恩" in mode:note+=" 神恩不需专注但另外支付法术位与独立附赠。"
                        if mode=="次轮至圣斩":note+=f" 后续每轮保留附赠，按余位{remaining[:2]}尝试独立至圣斩。"
                        if cls=="Warlock":note+=" 兼容XGE咒剑扩表的Branding Smite按XPHB正式重印。"
                        if gear.defender:note+=" 回力标枪+1合乎战斗准备；钢铁守卫只有一次动作。"
                        route=Route(label,tr,Access(spend,special={"cold":0,"warn":1,"ongoing":2}[window]),
                                    gear.reach,note,gear.loadout,conc=True)
                        out.append(route)
                        # Actual separate resource pools. Neither feature casts a
                        # second spell or uses the BA that just cast Shining Smite.
                        if window=="cold" and cls=="Artificer" and level>=9:
                            charges=max(1,primary(level)//2) if sustain or not spend else primary(level)
                            rider=dict(key="奥能震荡",dice=dice(4 if level>=15 else 2,6),charges=charges)
                            combo=[[dict(e,onceBonus=rider) if e["kind"]=="attack" else e for e in t] for t in tr]
                            out.append(route.variant(name=label.replace("闪耀斩·","闪耀斩·奥能震荡·",1),turns=combo,
                                access=replace(route.access,spend=1),ledger=note+" 9级起战地匠师命中魔法武器或钢铁守卫命中可触发奥能震荡，整场使用次数已按休息预算分配。"))
                        if window=="cold" and cls=="Warlock" and level>=5 and near and remaining:
                            charge=min(remaining)
                            combo=[[dict(e,onceBonus=dict(key="魔能斩",dice=dice(charge+1,8),charges=1))
                                    if e.get("weapon")=="main" and not e.get("pet") else e for e in t] for t in tr]
                            out.append(route.variant(name=label.replace("闪耀斩·","闪耀斩·魔能斩·",1),turns=combo,
                                access=replace(route.access,spend=1),ledger=note+f" 同一契约武器命中可另付一枚{charge}环契约位用魔能斩；每场只一次，未给击倒假设。"))
    return out
