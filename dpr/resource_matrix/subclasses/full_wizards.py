"""Wizard subclass witnesses, including conditional schedules for minions and Portent."""
from dataclasses import replace

from ..model import Access, Route, attack, auto, budget, cantrip, dice, proficiency, save, slots, targets
from .full_helpers import (ability, attach, ba_free, can_spend, count, expanded,
                           extra_value, fallback, first_event, own, player_attack,
                           rounds, spell_matches)
from .full_bards import spell_and_weapon


def minions(lv,lane,base):
    """A finite prepared cohort and an explicit opportunity-costed extreme cohort."""
    close=lane.startswith("close");group=count(lane);n=rounds(lane)
    mod,hit,dc=ability(lv)
    out=[]
    if group==1:
        familiar=attack(dice(1,6),3+(mod if lv>=6 else 0),5,pet=True,ownerTurnReaction=True)
        out.append(Route("骷髅魔宠代打",[[familiar] for _ in range(n)],Access(),5 if close else 80,
                         "放弃本人攻击动作的一击，骷髅魔宠反应攻击并消耗自己的反应。","魔宠",boon=False))
    if lv<6:return out
    for r in base:
        if not own(r):continue
        if "不死生物召唤术" in r.name or "Battle Familiar" in r.name or "战斗魔宠" in r.name:
            rows=[[dict(e,flat=e.get("flat",0)+mod) if e.get("pet") else e for e in t] for t in r.turns]
            if "不死生物召唤术" not in r.name and any(sum(e.get("pet",False) and e["kind"]=="attack" for e in t)>1 for t in r.turns):
                continue  # never also apply Withering Strike to a non-undead second summon
            if rows!=r.turns:
                out.append(can_spend(r,"凋萎打击",rows,"召唤亡灵／以战斗魔宠强化现有不死魔宠保留其类型；60尺内亡灵每击加智力。"))
    if group>1:
        # Independent arrows directed to unrelated victims do not create an area attack.
        if not close and lv>=14:
            splash=save(dice(1,6),dc,"dex",targets=3)
            out.append(Route("熄灭亡灵·骷髅殉爆",[[splash]],Access(1,special=2),60,
                             "已控制的骷髅在目标旁死亡；2个未用生命骰给1d6，死亡事件本身须有来源。","亡灵",occupied=0))
        return out
    if n==1:
        # Animate Dead gives skeletons real turns of their own; no free Readied
        # actions can be banked before the fight. The special familiar above
        # has an explicit reaction *during* its owner's attack instead.
        return out
    # Three different skeletons can be created on day one by the free Animate
    # Dead cast at effective level 4. Once assembled over two days, that same
    # cast maintains six skeletons daily. A pile of free humanoid corpses and
    # uninterrupted control is never a consequence of class level alone.
    for r in base:
        if not own(r):continue
        cohort=attack(dice(1,6),3+mod,5,count=6,pet=True)
        rows=[]
        for i,t in enumerate(r.turns):
            # First BA commands a general repeated task. After that the skeletons
            # carry it out without additional BAs until target is dealt with.
            if not ba_free(r,0):break
            rows.append(t+[cohort])
        if len(rows)==n:
            out.append(can_spend(r,"六骷髅·已建立控制",rows,
                        "专属免费四环等效操纵死尸维持六具骷髅。需六堆类人骸骨、至少两日及持续控制，有预警才计。",
                        special=1,reach=min(r.reach,80)))
    pool=[k for k in slots("Wizard",lv) if k>=3]
    # RAW raising +2 per higher slot and maintenance base four, not another
    # horde for each past long rest. One free effective-4 cast is included.
    cohort_size=6+sum(4+2*(min(9,k+1)-3) for k in pool)
    unit=attack(dice(1,6),3+mod,5,count=cohort_size,pet=True)
    out.append(Route(f"满额维持亡灵群·{cohort_size}骷髅",[[fallback(lv),unit] for _ in range(n)],
                     Access(1,special=2),5 if close else 80,
                     "以免费法术和今日所有三环以上法位维持已累积的类人骸骨。首轮附赠下令；本人剩余动作只用戏法；默认权重为零。",
                     "亡灵"))
    return out


def payable(level, costs):
    """Reserve concrete slots from lowest legal rank to highest."""
    inventory=sorted(slots("Wizard",level))
    for rank in sorted(costs,reverse=True):
        index=next((i for i,s in enumerate(inventory) if s>=rank),None)
        if index is None:return False
        inventory.pop(index)
    return True


def twins(lv,lane,base):
    if lv<14:return []
    near=lane.startswith("close");area=lane.endswith("aoe");n=rounds(lane);group=count(lane)
    if lane.endswith("burst"):return []
    mod,atk,dc=ability(lv);out=[]
    for spend in (0,1):
        pool=list(budget("Wizard",lv,n==3 or not spend))
        if not pool:continue
        # One free use a day. For two fights the other must reserve a *separate*
        # slot of level >=5 to restore it. Require a genuine spare such slot.
        twice=n==3 or not spend
        if twice and not payable(lv,[pool[0],pool[0],5]):continue
        rank=pool[0]
        if rank<3:continue
        forms=[("妖精",6,3,3,2),("元素",10,4,4,1),("魔裔",6,3,6,2),("龙灵",6,4,5,1)]
        if lv>=19:
            forms.append(("暴龙",10,5,6,2))
        for name,face,flat,minimum,nd in forms:
            if rank<minimum or area and name!="龙灵":continue
            # Caster stands near for the weapon-cantrip follow-up, or summons out at range.
            if near and n==1:continue
            attacks=attack(dice(nd,face),flat+rank,atk,pet=True,count=2*(rank//2))
            breaths=[save(dice(2,6),dc,"dex",targets=group)]*2 if name=="龙灵" else []
            pet=breaths if area else [attacks,*breaths]
            turns=[pet]+[pet+[fallback(lv)] for _ in range(n-1)]
            epic=name=="暴龙"
            extra=(" 19级魔法学派掌握恩惠选咒法及召唤恐龙，另一史诗恩惠被替换。免费施法不能双召。" if epic else "")
            note=f"一份{rank}环位、一个专注，两只同种灵体各有原数攻击与半数HP；连续两场另留五环恢复双召。"+extra
            access=Access(spend,build=int(epic))
            out.append(Route(name+"双召",turns,access,5 if near else 60,note,"施法",boon=not epic,conc=True))
            if not area:
                # Cast the *single* nonconcentration Battle Familiar ahead of
                # initiative. A second, separately paid cast summons two spirits.
                # Each companion is free to take its turn without a command BA.
                fam_rank=next((k for k in range(9,1,-1)
                          if payable(lv,[rank,k]*2+[5] if twice else [rank,k])),None)
                if fam_rank:
                    fam=attack(dice(1,8),fam_rank+3,atk,count=fam_rank//2,pet=True)
                    seq=[row+[fam] for row in turns]
                    out.append(Route(name+"双召＋战斗魔宠（预先召唤）",seq,replace(access,special=1),
                                     5 if near else 60,note+f" 另用{fam_rank}环位提前召一只战斗魔宠；无专注、独立先攻，已在场。","施法",boon=not epic,conc=True))
            if n==3 and spend and not near and len(pool)>=3:
                seq=[pet]+[pet+[attack(dice(2,10),0,atk,count=r)] for r in pool[1:3]]
                # Ensure room for both the itinerary and the extra daily slot.
                if payable(lv,list(pool[:3])*2+[5]):
                    out.append(Route(name+"双召＋咒火闪焰",seq,replace(access,spend=1),60,
                                     "本场召唤及两轮咒火分别支付三个位，两场完整预留一次额外五环位恢复双召。"+extra,
                                     "施法",boon=not epic,conc=True))
    return out


def evoker(lv,lane,base):
    out=[];mod,hit,dc=ability(lv);near=lane.startswith("close");group=count(lane);n=rounds(lane)
    eligible=("Scorching Ray","Fireball","Burning Hands","Lightning Bolt","Shatter","Thunderwave",
              "Flame Strike","Sunburst","Cone of Cold","Ice Storm","Chain Lightning","Meteor Swarm",
              "Spellfire Flare","Spellfire Storm","Magic Missile","Fire Bolt","火焰箭","Word of Radiance",
              "Thunderclap","Sword Burst","Acid Splash")
    for r in base:
        if not own(r):continue
        rows=[]
        for t in r.turns:
            new=[]
            for e in t:
                free=(e.get("cantrip") or r.loadout=="职业戏法" or r.name in ("火焰箭","翠炎剑·命中并跳火"))
                if not free:new.append(e);continue
                if e["kind"]=="save":new.append(dict(e,half=True))
                elif e["kind"]=="attack":new.append(dict(e,halfOnMiss=True))
                else:new.append(e)
            rows.append(new)
        improved=can_spend(r,"强力戏法",rows,"攻击未中或豁免成功只造成半数戏法伤害，附带效果仍须命中。")
        if rows!=r.turns:out.append(improved)
        if lv>=10 and spell_matches(r,eligible) and (r.loadout in ("施法","职业戏法")):
            turns=[]
            for i,t in enumerate(rows):
                if i and "三轮分摊" not in r.name and "火焰箭" not in r.name:
                    turns.append(t);continue
                turns.append(first_event(t,lambda e:not e.get("pet"),lambda e:dict(e,flat=e.get("flat",0)+mod)))
            out.append(can_spend(improved,"塑能强化",turns,"属于法师塑能法术，一次伤害掷骰加智力；多个射束不逐束增加。"))
    if lv>=14:
        # Highest eligible level is five even when the benchmark caster has 8th/9th
        # slots. Maximize only damage on the turn of casting. A second use takes
        # 2d12 per spell level; keep it on a separate sacrifice view.
        for name,minimum,reach,stat,num,face,flat,half in (
                ("五环火球",3,150,"dex",10,6,mod,True),("五环粉碎音波",2,60,"con",6,8,mod,True),
                ("五环雷鸣波",1,15,"con",6,8,mod,True),("五环燃烧之手",1,15,"dex",7,6,mod,True),
                ("五环突触震爆",5,120,"int",8,6,0,True)):
            if near!=(reach<=15):continue
            e=save(dice(num,face,face),dc,stat,half=half,flat=flat,targets=group)
            # Sustained can use a free Overchannel in one battle and pay recoil in
            # the other; the exchange is exposed only in the sacrifice scenario.
            out.append(Route("超限引导·"+name,[[e]]+[[fallback(lv)] for _ in range(n-1)],
                             Access(1,special=2 if n==3 else 0),reach,
                             "五环施法，首轮所有伤害骰取满。持续两场第二次承担10d12反噬。","施法"))
    return out


def wizard(spec,lv,lane,base):
    name=spec.name;near=lane.startswith("close");area=lane.endswith("aoe")
    n=rounds(lane);group=count(lane);mod,atk,dc=ability(lv);pb=proficiency(lv)
    out=expanded(spec,lv,lane) if name=="Illusionist" else []
    choices=base+out
    if name in ("Bladesinger","Bladesinging"):
        return out+spell_and_weapon(spec,lv,lane,choices)
    if name=="Abjurer":return out
    if name=="Evoker":return out+evoker(lv,lane,choices)
    if name=="Conjurer":return out+twins(lv,lane,choices)
    if name=="Necromancer":return out+minions(lv,lane,choices)
    if name in ("Chronurgy Magic","Graviturgy Magic") and not near:
        from .full_dunamancy import permitted,schedules
        source_list=permitted(name)
        for spend in (0,1):
            rank=max(budget("Wizard",lv,n==3 or not spend))
            for spell,lq,face,dice0,reach,stat in (
                    ("Magnify Gravity",1,8,2,60,"con"),("Gravity Sinkhole",4,10,5,120,"con"),
                    ("Pulse Wave",3,6,6,30,"con"),("Gravity Fissure",6,8,8,100,"con"),("Dark Star",8,10,8,150,"con")):
                if rank<lq or spell.casefold() not in source_list:continue
                e=save(dice(dice0+(rank-lq)*int(spell!="Dark Star"),face),dc,stat,targets=group)
                seq=[[e]]+[[e,fallback(lv)] if spell=="Dark Star" else [fallback(lv)] for _ in range(n-1)]
                out.append(Route(spell,seq,Access(spend),reach,"荒洲原书限定法表；重力裂隙的内外区域不可对同一目标重复计伤。","施法",conc=spell=="Dark Star"))
        out+=schedules(name,lv,lane)
        choices=base+out
    if name in ("Diviner","Chronurgy Magic"):
        target=targets()[lv,lane]
        for r in choices:
            if not own(r):continue
            outturns=[]
            for i,t in enumerate(r.turns):
                if i:outturns.append(t);continue
                def alter(e):
                    if e["kind"]=="save":
                        p=max(0,min(1,(e["dc"]-1-target["saves"][e["stat"]])/20))
                        # In a repeatable two-encounter plan allocate one Portent
                        # per fight. A spend burst may select from all daily rolls.
                        count_rolls=1 if n==3 or name=="Chronurgy Magic" else 2+int(lv>=14)
                        return dict(e,firstSaveFailProbability=1-(1-p)**(1+count_rolls))
                    return dict(e,edge=True)
                outturns.append(first_event(t,lambda e:e["kind"]=="save" or player_attack(e),alter))
            if outturns!=r.turns:out.append(can_spend(r,"预兆" if name=="Diviner" else "时间变换",outturns,
                        "选用能使一次豁免失败的已知骰，否则正常掷骰；时间变换只重掷一次。群攻只影响第一名受术者。",
                        spend=int(n==1),reach=min(r.reach,30) if name=="Chronurgy Magic" else r.reach))
            if name=="Chronurgy Magic" and lv>=14:
                rows=[first_event(r.turns[0],lambda e:e["kind"]=="save",lambda e:dict(e,firstSaveFailProbability=1)),*r.turns[1:]]
                if rows!=r.turns:out.append(can_spend(r,"收束未来",rows,"反应使一名目标的豁免直接失败；本人获得一层力竭。",spend=1,special=2,reach=min(60,r.reach)))
        if name=="Chronurgy Magic" and lv>=10 and not near and n==1:
            fire=save(dice(9,6),dc,"dex",targets=group)
            for r in choices:
                if not own(r) or sum(k>=4 for k in slots("Wizard",lv))<2:continue
                seq=[r.turns[0]+[fire],*r.turns[1:]]
                out.append(r.variant(name=r.name+"／奥术存珠·盟友释放",turns=seq,
                                   access=replace(r.access,spend=1,allies=1,special=1),
                                   ledger=r.ledger+" 预先一小时另付四环位存火球；队友动作释放。不借用队友本职攻击。"))
    elif name=="Graviturgy Magic":
        if lv>=14 and not near:
            gravity=save(dice(2,10),dc,"str",targets=group)
            out.append(Route("事件视界",[[gravity]]+[[gravity,fallback(lv)] for _ in range(n-1)],
                             Access(1),30,"动作启动专注，进入30尺场的敌人每回合开始做力量豁免；第二战用三环恢复。","学派能力",conc=True))
    elif name=="Enchanter" and lv>=6 and not near and area:
        for spend in (0,1):
            pool=budget("Wizard",lv,not spend)
            if max(pool)>=2:
                # Native spell at a second-level slot hits one; Split makes it two.
                # At a third-level slot native two become three in the same casting.
                victims=min(group,max(pool))
                out.append(Route("分裂惑控·心灵鞭笞",[[save(dice(3,6),dc,"int",targets=victims)]],Access(spend),90,
                                 "一次智力次长休池的分裂：二环位双目标、三环位三目标；每个目标仍只受3d6。","施法"))
    elif name=="Illusionist" and lv>=6 and not area and n==3:
        pet=attack(dice(2,6),6,atk,pet=True)
        out.append(Route("幻影生物·免位妖精",[[pet]]+[[pet,fallback(lv)] for _ in range(n-1)],Access(1),5 if near and n==3 else 60,
                         "妖精召唤术每天免位一次，半HP。两战均使用时另一战支付三环位。","施法",conc=True))
    elif name=="Order of Scribes" and not near:
        if lv>=6:
            for spend in (0,1):
                rank=max(budget("Wizard",lv,n==3 or not spend))
                e=save(dice(rank+2,6),dc,"dex",targets=group)
                out.append(Route("显化心灵·远距燃烧之手",[[e]]+[[fallback(lv)] for _ in range(n-1)],Access(spend),60,
                                 "首轮附赠将书灵显化于60尺内，燃烧之手从其位置发出，计一次熟练次投射。","施法"))
        if lv>=10:
            e=save(dice(4,8),dc,"con",targets=group) if area else attack(dice(2,6),0,atk,count=4)
            out.append(Route("抄写大师卷轴",[[e]]+[[fallback(lv)] for _ in range(n-1)],Access(1),60,
                             "长休制作二环粉碎音波或灼热射线，按三环施放，一天一卷。","施法"))
    elif name=="Transmuter":
        if lv>=6 and not near and not area:
            for r in choices:
                if not own(r) or not r.name.startswith("活化物体"):continue
                rows=[[dict(e,dice=e["dice"]+dice(1,4)) if e.get("pet") else e for e in t] for t in r.turns]
                out.append(can_spend(r,"强化变化",rows,"活化物体本身没有攻击检定或豁免，升一有效环阶；小物体每击再加1d4。"))
    elif name=="War Magic":
        if lv>=6:
            for r in choices:
                if not own(r) or r.loadout not in ("职业戏法","施法","武器戏法"):continue
                # One surge after a long rest. Its flat force damage applies to
                # only one damaged enemy, independently from a save-halved roll.
                def benefit(e):
                    return dict(e,onceBonus={"flat":lv//2,"crit":False,"key":"powerSurge"})
                t=r.turns[0]
                if any(e["kind"] in ("auto","save") and (e["kind"]=="auto" or e.get("half")) for e in t):
                    row=t+[auto([],lv//2)]
                else:row=first_event(t,player_attack,benefit)
                if row!=t:out.append(can_spend(r,"能量涌动",[row,*r.turns[1:]],"长休的一枚真实库存，仅向一个已受伤目标附加等级一半。",spend=1,special=int(n==3)))
        if lv>=14 and not near and n==1:
            defend=auto([],lv//2,targets=group)
            out.append(Route("偏斜护罩",[[defend]],Access(1,special=2),60,"本人确实被命中或豁免失败才可反应，下一轮只能施戏法。","学派能力",occupied=0))
    return out
