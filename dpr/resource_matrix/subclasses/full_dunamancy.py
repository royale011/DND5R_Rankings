"""EGW chapter 4: common, one-star and two-star spells on two distinct sheets."""
from functools import lru_cache
import os
from statistics import median
from ..model import Access,Route,attack,auto,budget,cantrip,dice,primary,proficiency,read,save,targets
from ..drops import match_cr,target_after_owner
from .full_helpers import fallback

def permitted(name):
    return table_spells(name,os.environ.get("DND5R_EGW_SPELL_SCOPE")=="both")

@lru_cache(None)
def table_spells(name,same_book):
    book=read("book/book-egw.json")
    def visit(o):
        if isinstance(o,dict):
            if o.get("name")=="Dunamancy Spell List":yield o
            for value in o.values():yield from visit(value)
        elif isinstance(o,list):
            for value in o:yield from visit(value)
    import re
    section=next(visit(book))
    def text(o):
        if isinstance(o,str):yield o
        elif isinstance(o,dict):
            for value in o.values():yield from text(value)
        elif isinstance(o,list):
            for value in o:yield from text(value)
    permitted=set()
    for value in text(section):
        found=re.search(r'\{@spell ([^}|]+)(?:\|[^}]*)?\}(\*{0,2})',value)
        if not found:continue
        stars=len(found[2])
        if not stars or stars==(1 if name=="Chronurgy Magic" else 2) or same_book:
            permitted.add(found[1].casefold())
    return permitted

def schedules(name,lv,lane):
    near=lane.startswith("close");sus=lane.endswith("sustained");area=lane.endswith("aoe")
    if near:return []
    known=permitted(name);dc=8+primary(lv)+proficiency(lv)
    rr=3 if sus else 1;count=3 if area else 1
    out=[]
    if not area and "sapping sting" in known:
        hit=save(dice(cantrip(lv),4),dc,"con",half=False,castSpell="Sapping Sting")
        out.append(Route("Sapping Sting",[[hit] for _ in range(rr)],Access(),30,
            "荒洲共用戏法，单体体质失败才造成伤害。倒地另列控制。","施法"))
    for spend in (0,1):
        pool=budget("Wizard",lv,sus or not spend)
        if not pool:continue
        rank=pool[0]
        if "time ravage" in known and rank>=9 and not area:
            hit=save(dice(10,12),dc,"con",castSpell="Time Ravage")
            out.append(Route("Time Ravage",[[hit]]+[[fallback(lv)] for _ in range(rr-1)],Access(spend,gear=1),90,
                "实际九环位并消耗价值5000GP的钻石尘沙漏。年龄后果另计。","施法"))
        if "reality break" in known and rank>=8 and sus:
            start=save([],dc,"wis",half=False,castSpell="Reality Break",dunamancy="realityStart")
            tick=auto(dice(8,12),dunamancy="realityTick",dc=dc,stat="wis")
            end=dict(tick,triggerChance=target_after_owner(lv,lane))
            out.append(Route("Reality Break／逐次豁免",[[start,tick],[fallback(lv),tick],[fallback(lv),end]],
                Access(spend),60,"八环专注。仅首次感知豁免失败才生效，每个目标回合开始实际掷d10，回合末重豁免。","施法",conc=True))
        if "ravenous void" in known and rank>=9 and (sus or area):
            cr=targets()[lv,lane]["cr"];escape=median((m["str"]-10)//2 for m in match_cr(cr))
            tick=auto(dice(5,10),targets=count,dunamancy="voidTick",dc=dc,stat="str",escapeMod=escape)
            end=dict(tick,triggerChance=target_after_owner(lv,lane))
            seq=[[tick],[tick],[end]] if area else [[tick],[fallback(lv),tick],[fallback(lv),end]]
            out.append(Route("Ravenous Void／从球内脱离",seq,Access(spend),1000,
                "九环专注，第一轮在目标占据的空间开球，伤害等到目标行动。默认对方用动作作力量检定脱离球体，再以力量豁免抗后续引力。","施法",
                conc=True,occupied=1/3 if area else 1))
            if area and len(pool)>=3:
                seq=[[tick]]
                for i in (1,2):
                    blast=save(dice(pool[i]+5,6),dc,"dex",targets=count,castSpell="Fireball")
                    seq.append([blast,end if i==2 else tick])
                out.append(Route("Ravenous Void＋两次火球术",seq,Access(spend),150,
                    f"实付{list(pool[:3])}三枚法术位，后两轮火球与引力触发分别结算。","施法",conc=True))
        if "tether essence" in known and area and any(k>=7 for k in pool) and len(pool)>=3:
            available=list(pool);paid=min(k for k in available if k>=7);available.remove(paid)
            if available[1]<3:continue
            bind=save([],dc,"con",targets=2,half=False,saveDisadv=True,castSpell="Tether Essence",dunamancy="tetherStart")
            seq=[[bind]]
            for i in range(2):
                fire=save(dice(available[i]+5,6),dc,"dex",targets=3,castSpell="Fireball",dunamancy="tetherArea")
                seq.append([fire])
            out.append(Route("Tether Essence＋两次火球术",seq,Access(spend,gear=1),60,
                f"250GP白金细线被消耗。两名相距至多30尺的敌人均须体质劣势豁免失败。维持专注，后两轮各付{available[:2]}环火球，每次原损失只映射一次，任一端清零后解除。","施法",conc=True))
    return out

