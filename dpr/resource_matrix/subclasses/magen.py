"""An independently acting IDRotF magen deployed on a previous day."""
from dataclasses import replace
from functools import lru_cache
from ..model import Access,Route,attack,auto,dice,primary,read,save

def boon_weight(cls,lv,spec):
    if lv<19:return 0.
    name=getattr(spec,"name","")
    if cls in ("Bard","Wizard","Sorcerer") or name in ("The Genie","Arcana Domain"):return 0.
    if cls=="EldritchKnight" or name in ("Eldritch Knight","Arcane Trickster","Warrior of the Mystic Arts"):return .004
    return {"Artificer":.015,"Cleric":.01,"Druid":.01,"Warlock":.008,"Paladin":.003,"Ranger":.003}.get(cls,0.)

def source(cls,lv,spec,option="ordinary"):
    if cls in ("Bard","Wizard") and lv>=13:return "native"
    if "+magen" in option and boon_weight(cls,lv,spec):return "boon"
    if lv>=17 and (cls=="Sorcerer" or cls=="Cleric" and getattr(spec,"name","")=="Arcana Domain"
                   or cls=="Warlock" and getattr(spec,"name","")=="The Genie"):return "wish"
    if cls=="Cleric" and lv==20:return "intervention"
    return ""

def preparation(cls,lv,spec,variant,option="ordinary"):
    route=source(cls,lv,spec,option)
    if not route:return 0.
    # A single named CR 3 guardian, considered only when the primary deployment
    # slot is still vacant. Published recipe and threat determine prerequisites.
    # These conditional opportunities can be varied separately at a table.
    native=route=="native"
    willing=.58 if getattr(spec,"short","") in ("Necromancy","Necromancer") else .24
    learned=.30 if cls=="Wizard" else .11
    project={"scarce":.10,"rich":.70,"extreme":1.}.get(variant,.32)
    material={"scarce":.10,"rich":.75,"extreme":1.}.get(variant,.36)
    if native:
        return project*material*learned*willing
    if route=="boon":return project*material*.60
    if route=="intervention":return project*.18*willing
    return project*.35*willing  # the separate Wish avoids component and casting time

@lru_cache(None)
def blocks():
    return {r["name"]:r for r in read("bestiary/bestiary-idrotf.json")["monster"] if "Magen" in r["name"]}

def routes(cls,level,lane,spec,base,option="ordinary"):
    method=source(cls,level,spec,option)
    if not method or lane.endswith("burst"):return []
    from .planar import _owners
    owners=_owners(base,level,lane)
    near=lane.startswith("close");area=lane.endswith("aoe");n=1 if area else 3
    if not near:
        owners=[*owners,Route("保留本人行动",[[] for _ in range(n)],Access(),60,"本人保留行动。","部署",occupied=0.)]
    sheet=blocks()["Galvan Magen"]
    npc=(sheet["dex"]-10)//2
    kw=dict(pet=True,deployedActor=True,npcId="Galvan Magen",npcInitiative=npc,ownerInitiative=2)
    # A 60-foot line is a real area. Only two adjacent members of a close
    # pair, or the three arranged distant targets, can fit the benchmark line.
    arc=save(dice(4,10),14,"dex",targets=(2 if near else 3) if area else 1,**kw)
    touch=attack(dice(1,6),4,6,count=2,**kw)
    res=[]
    for r in owners:
        # It can move thirty feet after discharging in the 60-foot formation,
        # then move again before its second action. A five-foot-wide line can
        # pass to one side of an allied melee attacker.
        reach=r.reach if near else min(60,r.reach)
        tr=[]
        for i,t in enumerate(r.turns):
            actions=[arc] if not i else [dict(arc,recharge=True)]
            if i and not area:actions.append(dict(touch,whenNoBreath=True))
            tr.append([*t,*actions])
        pay={"native":"七环一小时。",
             "boon":"十九级学派宗师选择变化学派和本法术，招牌奥秘每日一次免位，仍要全额材料。",
             "wish":"九环祈愿复制，免材料。",
             "intervention":"二十级高等神圣干预复制祈愿，另计2d4次长休冷却。"}[method]
        loss="死灵学派的不死历练可免除这次最大HP削减。" if getattr(spec,"short","")=="Necromancy" or getattr(spec,"short","")=="Necromancer" else "承担3点HP上限。"
        res.append(replace(r,name="预部署电魔卫／"+r.name,turns=tr,reach=reach,deploy="magen",
            unit_opportunity=single_alternative(level,lane,len(tr)) if area else None,
            ledger=pay+"上次准备日造好的一名CR3电魔卫。原生及恩惠材料为500 GP水银和人偶，另需1500 GP可复用水晶棒。"+loss+"独立先攻，群伤另核其单体后备。 "+r.ledger))
    return res

@lru_cache(None)
def single_alternative(lv,lane,rounds=1):
    from ..engine import node,SEED
    from ..model import targets
    tar=dict(targets()[lv,lane],count=1)
    # Both choices are available when choosing whether to spend the area action.
    touch=attack(dice(1,6),4,6,count=2);arc=save(dice(4,10),14,"dex")
    choices=[[[touch] for _ in range(rounds)],
             [[arc]]+[[dict(arc,recharge=True),dict(touch,whenNoBreath=True)] for _ in range(rounds-1)]]
    rows=node([dict(target=tar,turns=q,salt=lv*23) for q in choices],8192,SEED^142173)
    return max(q[1] for q in rows)

