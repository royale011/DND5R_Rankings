"""Cross-book concentration and multi-attack spells, with separate slot payments."""
from functools import lru_cache

from ..model import (Access, Route, attack, budget, cantrip, dice, knows,
                     proficiency, save, spell_data, targets, turret_levels)
from .adoption import mod_for, slot_owner
from .resources import has_source


# One spell attack per projectile; these are the actual upcast schedules.
VOLLEYS = {
    "Flurry": ("Flurry（WoW）", 3, 3, 6, 0),
    "Spellfire Flare": ("咒火闪焰", 1, 2, 10, 0),
    "Scorching Ray": ("灼热射线", 2, 2, 6, 1),
}


def granted(spec, level, spell):
    if spec is None or level<3:return False
    def strings(x):
        if isinstance(x,str):yield x.split("|")[0].split("#")[0].lower()
        elif isinstance(x,list):
            for item in x:yield from strings(item)
        elif isinstance(x,dict) and not set(x)&{"choose","all"}:
            for item in x.values():yield from strings(item)
    for option in spec.record.get("additionalSpells",()):
        for mode in ("prepared","known","innate"):
            for rank,entries in option.get(mode,{}).items():
                if rank.isdigit() and level>=int(rank) and spell.lower() in strings(entries):return True
    return False


def available(cls,level,spec,name):
    if cls=="ValorTurret":
        return knows(cls,level,name)
    if has_source(cls,level,name,spec) or granted(spec,level,name):return True
    return bool(spec and spec.name=="College of Lore" and level>=6
                and spell_data()[name][1]&{"Wizard","Druid","Cleric"})


def split_beams(event,number,group):
    if number<group and group>1 and number<2:return []
    return [dict(event,count=number//group+int(t<number%group),target=t)
            for t in range(min(number,group))]


def spell_event(level,cls,spec,spell,rank,rider,group,edge=False):
    mod=mod_for(cls,level,spec);hit=mod+proficiency(level)
    if spell=="Eldritch Blast":
        count=cantrip(level)
        agonizing=cls=="Warlock" and level>=2 or cls=="ValorTurret" and turret_levels(level)[1]>=2
        shot=attack(dice(1,10)+rider,mod if agonizing else 0,hit,edge=edge,
                    cantrip=True,castSpell=spell)
    elif spell in VOLLEYS:
        _,_,n,die,additional=VOLLEYS[spell];count=rank+additional
        shot=attack(dice(n,die)+rider,0,hit,edge=edge,castSpell=spell)
    elif spell=="True Strike":
        count=1
        shot=attack(dice(1,8)+dice(cantrip(level)-1,6)+rider,mod,hit,castSpell=spell,cantrip=True,weapon="main")
    else:
        count=1
        sides=10 if spell=="Fire Bolt" else 8
        shot=attack(dice(cantrip(level),sides)+rider,0,hit,edge=edge,cantrip=True,castSpell=spell)
    return split_beams(shot,count,group)


def fallback(cls,level,spec):
    if available(cls,level,spec,"Eldritch Blast"):return "Eldritch Blast"
    if available(cls,level,spec,"Fire Bolt"):return "Fire Bolt"
    if available(cls,level,spec,"True Strike"):return "True Strike"
    if available(cls,level,spec,"Starry Wisp"):return "Starry Wisp"
    return None


def rain_routes(cls,level,lane,spec):
    if lane.startswith("close") or not all(available(cls,level,spec,s) for s in ("Rain of Fire","Eldritch Blast")):
        return []
    area=lane.endswith("aoe");sustained=lane.endswith("sustained")
    group=3 if area else 1;out=[]
    for spend in (0,1):
        pool=budget(slot_owner(cls,spec),level,sustained or not spend)
        if not pool or pool[0]<3:continue
        rank=pool[0];mod=mod_for(cls,level,spec)
        rain=save(dice(rank,8),8+proficiency(level)+mod,"dex",targets=group,castSpell="Rain of Fire")
        # The persistent tick is not a new cast, and receives no feat Hit Dice.
        tick=dict(rain);tick.pop("castSpell")
        beams=spell_event(level,cls,spec,"Eldritch Blast",0,dice(1,6),group,edge=True)
        for prepared in (False,True):
            access=Access(spend,special=int(prepared))
            if area:
                # Freely splitting EB beams is single-target delivery. Only the
                # Cylinder's real area damage contributes to the group numerator.
                label="预铺区域" if prepared else "冷启"
                rows=[[tick if prepared else rain],[tick],[tick]]
                out.append(Route("雨火术·柱形范围（"+label+"）",rows,access,120,
                                 "20尺半径圆柱覆盖三人。每敌每轮仅一次豁免；三轮内持续留在区域，魔能爆射束的伤害另计单体。",
                                 "施法",conc=True,occupied=0 if prepared else 1/3))
                continue
            if sustained:
                first=([tick,*beams] if prepared else [rain])
                turns=[first,[tick,*beams],[tick,*beams]]
            else:
                # A creature's end-of-turn save is not the caster's burst.
                turns=[beams if prepared else [rain]]
            label="预铺区域" if prepared else "冷启"
            note=(f"本人专注{rank}环雨火，120尺内20尺半径。魔能爆仅对仍在柱内的目标逐束优势、各加1d6暗蚀。"
                  "冷启首轮动作施雨火；已铺版本要求敌人进入既有区域，向完整HP起算。敌位移动时搬柱另耗主动作。"
                  "三轮固定站位每敌每轮仅记一次降雨；本人首回合爆发不计敌方回合末。")
            out.append(Route("雨火术＋魔能爆（"+label+"）",turns,access,120,note,"施法",conc=True))
    return out


def caster_bonus_weapon(cls,level,spec):
    name=spec.name if spec else ""
    if cls=="ValorTurret":return turret_levels(level)[2]>=14
    return level>=14 and name in ("College of Valor","Bladesinger")


def cme_routes(cls,level,lane,spec):
    # CME adds damage to hits. None of these three ray spells gains a distinct
    # area or on-hit splash by splitting ordinary attacks among creatures.
    if not lane.startswith("close") or lane.endswith("aoe"):return []
    spells=[s for s in VOLLEYS if available(cls,level,spec,s)]
    owner=slot_owner(cls,spec)
    full_pool=budget(owner,level,False)
    if not spells or not full_pool:return []
    actual_cme=available(cls,level,spec,"Conjure Minor Elementals")
    familiar=available(cls,level,spec,"Battle Familiar")
    atwill=fallback(cls,level,spec)
    area=lane.endswith("aoe");sus=lane.endswith("sustained")
    group=2 if area else 1
    mod=mod_for(cls,level,spec); hit=mod+proficiency(level)
    out=[]
    for spend in (0,1):
        for multiple_rounds in ((False,True) if area else (sus,)):
            pool=budget(owner,level,multiple_rounds or not spend)
            if not pool:continue
            rounds=3 if multiple_rounds else 1
            for item in (False,True):
                auras=(8,) if item else tuple(sorted({s for s in pool if s>=4},reverse=True)) if actual_cme else ()
                for aura in auras:
                    rest=list(pool)
                    if not item:rest.remove(aura)
                    for prepared in (False,True):
                        # Familiar can contribute over three rounds, on its own
                        # initiative. In a one-turn window it cannot fire.
                        can_pet=familiar and multiple_rounds and not area and spend
                        fams=(0,*sorted({r for r in rest if r>=2},reverse=True)) if can_pet else (0,)
                        for pet_rank in fams:
                            remaining=list(rest)
                            if pet_rank:remaining.remove(pet_rank)
                            for spell in spells:
                                cn,minrank,_,_,_=VOLLEYS[spell]
                                # The Lore picks at 6-9 and the two new class-list
                                # choices at Bard 10 cannot supply three off-list spells.
                                if (cls=="Bard" and pet_rank and not item and level<=10
                                      and not (spec and spec.name=="College of Lore" and level>=10)):
                                    continue
                                if not any(r>=minrank for r in remaining):continue
                                rider=dice(aura-2,8)
                                # Modest spending uses at most one slotted damaging
                                # action in addition to the explicitly paid setup.
                                # High sustained spending still reserves two copies
                                # of every used slot via the paired budget.
                                beam_slots=[r for r in remaining if r>=minrank][:rounds if spend else 1]
                                seq=[];ranks_used=[]
                                for i in range(rounds):
                                    setup=i==0 and not prepared
                                    row=[]
                                    if not setup:
                                        if len(ranks_used)<len(beam_slots):
                                            rank=beam_slots[len(ranks_used)];ranks_used.append(rank)
                                            row=spell_event(level,cls,spec,spell,rank,rider,group,edge=cls=="Sorcerer")
                                        elif atwill:
                                            row=spell_event(level,cls,spec,atwill,0,rider,group,edge=cls=="Sorcerer")
                                    if not area and caster_bonus_weapon(cls,level,spec):
                                        # Single paid BA weapon attack. Use the locked
                                        # turret's pact attribute; other builds use DEX 16.
                                        stat=mod if cls=="ValorTurret" else 3
                                        row.append(attack(dice(1,6)+rider,stat,stat+proficiency(level),weapon="main"))
                                    if pet_rank:
                                        row.append(attack(dice(1,8),3+pet_rank,hit,pet=True,count=pet_rank//2))
                                    seq.append(row)
                                if not ranks_used or not any(seq):continue
                                pre=int(prepared)+int(bool(pet_rank))
                                label=("预施两法" if pre==2 else "已备魔宠，冷启CME" if pet_rank else
                                       "预施CME" if prepared else "冷启CME")
                                # The Vestige patron has four competing domains;
                                # only a fixed Light character has Scorching Ray.
                                fixed_light=bool(spec and spec.name=="Vestige Patron" and spell=="Scorching Ray")
                                access=Access(spend,build=int(fixed_light),gear=2 if item else 0,special=pre)
                                source="独立八环魔咒武器插件，同调一位" if item else f"本人{aura}环位"
                                note=(f"{source}、一个专注，15尺发散内逐次命中加{aura-2}d8。距目标10–15尺；"
                                      f"{cn}实际支付{ranks_used}，一回合一项耗位施法。"
                                      + (f"战前另花{pet_rank}环召来一只无专注战斗魔宠，其攻击不获CME。"
                                         if pet_rank else "")
                                      + (" 光明遗神领域配置。" if fixed_light else "")
                                      + ("多回合每项法位都可连续支付两场。" if multiple_rounds else "只计本人的实际回合。"))
                                out.append(Route(("八环插件" if item else "本职CME")+"＋"+cn+"（"+label+"）",
                                                 seq,access,15,note,"施法",conc=True))
    # Multiple aura/familiar slot permutations commonly dominate one another.
    # Keep witnessed scores at both the mean and first-round frontier, with the
    # spell, exact prep state, resource class and number of rounds held fixed.
    target=targets()[level,lane]
    from ..engine import rough
    groups={}
    for r in out:
        key=(r.name,r.access,len(r.turns))
        value=rough(r,target)
        front=rough(r.variant(turns=[r.turns[0]]),target)
        group=groups.setdefault(key,[])
        group.append((value,front,r))
    result=[]
    for rows in groups.values():
        best=max(rows,key=lambda x:(x[0],x[1]))
        first=max(rows,key=lambda x:(x[1],x[0]))
        result.append(best[2])
        if first[2] is not best[2]:result.append(first[2])
    return result


@lru_cache(maxsize=36)
def _cached(cls,level,lane,key):
    # The runner asks again for each mutually exclusive general-feat state.
    # The legal base portfolios depend on the class/subclass, not on that state.
    from .catalog import catalog
    spec=next(s for s in catalog() if s.key==key) if key is not None else None
    return rain_routes(cls,level,lane,spec)+cme_routes(cls,level,lane,spec)


def crossbook_routes(cls,level,lane,spec=None):
    """Only the new cross-book legal candidates, ready to extend a portfolio."""
    return list(_cached(cls,level,lane,spec.key if spec else None))
