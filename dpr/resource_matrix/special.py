"""Finite high-optimization alternatives and class-specific resource engines."""
from dataclasses import replace
from .model import (Access, Route, attack, auto, budget, cantrip, dice, knows,
                    primary, proficiency, repeated, save, slots, tier)


def special_routes(cls,lv,lane):
    near=lane.startswith("close")
    sus=lane.endswith("sustained")
    aoe=lane.endswith("aoe")
    rounds=3 if sus else 1
    pb,mod,step=proficiency(lv),primary(lv),cantrip(lv)
    hit=pb+mod
    out=[]
    def put(name,seq,reach,ledger,access=Access(),kit="施法",boon=True,conc=False):
        if near==(reach<=15):
            out.append(Route(name,seq[:rounds],access,reach,ledger,kit,boon,conc))
    # No concentration, usable on a spell cast from the object's charges; once per dawn.
    # A rare necklace is also a genuine Artificer plan starting at 14.
    if cls=="Artificer" and lv>=6 and not near and not aoe:
        pet=attack(dice(1,6),slots(cls,lv)[0],hit,pet=True)
        bow=attack(dice(1,8)+dice(step-1,6),mod+1+int(lv>=10),hit+1+int(lv>=10),weapon="main",cantrip=True)
        # XDMG wand: 1 charge for first-level spell, +1 level per extra.
        modest=auto(dice(5,4),5)
        put("自制飞弹魔杖＋仆从",[[modest,pet],[bow,pet],[bow,pet]],30,
            "6级可复制飞弹魔杖。每场首轮花3充能施三环飞弹，两场共6。仆从另行动。",kit="自制造物")
    if cls=="Artificer" and lv>=5 and aoe and not near:
        for spend in (0,1):
            pool=budget(cls,lv,not spend)
            if not pool or pool[0]<2:continue
            breath=save(dice(pool[0]+1,6),8+hit,"dex",targets=3)
            acid=save(dice(step,6),8+hit,"dex",half=False,targets=3)
            put("仆从代喷龙息",[[breath]],30,"本人附赠触及仆从施龙息术并维持专注。仆从飞30尺并用自己的魔法动作喷15尺锥。主人主动作仍可用。",
                Access(spend),kit="自制造物",conc=True)
            put("仆从代喷龙息＋主人酸液飞溅",[[acid,breath]],30,"主人附赠给仆从龙息，主动作施无位酸液；仆从自行移动、喷吐。两者均独立覆盖三只。",
                Access(spend),kit="自制造物",conc=True)
    if cls=="Artificer" and lv>=11:
        # Faerie Fire/Haste do not deal area damage. SSI can reproduce an actual
        # action Artificer spell, e.g. Tasha's Caustic Brew, at its base level.
        if not near and aoe:
            dc=8+hit
            brew=save(dice(2,4),dc,"dex",half=False,targets=3)
            acid=save(dice(step,6),dc,"dex",half=False,targets=3)
            put("仆从储法腐蚀液＋酸液飞溅",[[acid,brew]],30,
                "主人施酸液飞溅；仆从用储法物品的基础一环塔莎腐蚀液，敌方回合开始受一次2d4。",kit="自制造物")
    if cls in ("Cleric","Druid","Bard","Wizard","Sorcerer","Warlock","Artificer") and not aoe:
        # Class-specific +1/+2/+3 spell focuses are ordinary prize alternatives.
        if not near and cls in ("Wizard","Sorcerer","Warlock","Bard"):
            focus=min(3,tier(lv))
            for spend in (0,1):
                pool=budget(cls,lv,sus or not spend)
                if not pool:continue
                r=pool[0]
                if knows(cls,lv,"Spellfire Flare"):
                    spell=lambda rank:attack(dice(2,10),0,hit+focus,count=rank,edge=cls=="Sorcerer")
                    bolt=attack(dice(step,10),0,hit+focus,edge=cls=="Sorcerer")
                    turns=[[spell(r)]]+[[spell(pool[i]) if spend and i<len(pool) else bolt] for i in (1,2)]
                    put("职业法器＋咒火闪焰",turns,60,f"持专属法器 +{focus}；术士首轮附赠天生术法。消耗配对位或首轮单次位。",
                        Access(spend,gear=1))
    if cls in ("Paladin","Ranger") and aoe and near and lv>=2:
        # Fighting style grants access to Cleric/Druid cantrips; ordinary route.
        put("受祝战士／德鲁伊武士·近身戏法",[[save(dice(step,6),8+pb+3,"con",half=False,targets=2)]],5,
            "2级战斗风格选择施法路线，占用该角色的战斗风格。")
    # Native Druid/Wizard Shapechange is a concrete opt-in form, chosen before
    # initiative only in the warned branch. A transformed form has no own-turn
    # action remaining after a cold cast, and uses neither gear nor epic boon.
    if lv>=17 and 9 in slots(cls,lv) and knows(cls,lv,"Shapechange"):
        if near and not aoe:
            rend=attack(dice(3,8),8,14,count=3,pet=True)
            if sus:
                put("变形万物·成年金龙（冷启）",[[],[rend],[rend]],10,"首轮9环变形，此后各三次撕扯。仅1枚9环位、不能保证两场。",Access(1,special=1),kit="形态",boon=False,conc=True)
            put("变形万物·成年金龙（预警）",repeated([rend]),10,"先见过成年金龙、1500 GP材料；提前9环施法并持续专注。",
                Access(1,special=1),kit="形态",boon=False,conc=True)
    # A legendary FTD potion expressly replaces statistics. Current XDMG uses
    # a bonus action to drink a potion, leaving the normal action for the dragon.
    if near and not aoe:
        rend=attack(dice(3,8),8,14,count=3,pet=True)
        put("巨龙威仪药水·成年金龙撕扯",repeated([rend]),10,"一瓶传奇消耗品，附赠饮用后以形态动作撕扯三次，装备融入，无角色恩惠。",
            Access(1,gear=2,special=1),kit="形态",boon=False)
    if not near:
        breath=save(dice(12,10),21,"dex",targets=3 if aoe else 1)
        # Cold first breath; later turns may only use the breath when recharged.
        # Gold dragon's 2nd-level Guiding Bolt is an option in Multiattack at 60 ft.
        seq=[[breath]]+[[dict(breath,recharge=True),attack(dice(5,6),0,13,pet=True,whenNoBreath=True)]]*2
        put("巨龙威仪药水·成年金龙吐息",seq,60,"附赠饮用。60尺锥，对持续样本按5–6充能，每个未充能回合至多一发二环光导箭。",
            Access(1,gear=2,special=1),kit="形态",boon=False)
    if not aoe and near:
        # A dedicated personal weapon stores only upcast CME (project convention).
        # Main and two other attunements are separate; no tattoo on spell attacks.
        if cls in ("Wizard","Bard","Sorcerer","Warlock","Druid","Cleric","Artificer"):
            for warned in (False,True):
                if not warned and not sus:continue
                rest=budget(cls,lv,False)  # extreme encounter: one chosen fight
                def volley(i):
                    r=rest[i] if i<len(rest) else 0
                    if r and knows(cls,lv,"Spellfire Flare"):
                        return [attack(dice(2,10)+dice(6,8),0,hit+3,count=r,edge=cls=="Sorcerer")]
                    if cls=="Warlock":
                        eb=attack(dice(1,10)+dice(6,8),mod if lv>=2 else 0,hit+3,count=step)
                        return [eb,eb]  # same cantrip repeated via Illusionist's Bracers
                    e=attack(dice(step,10)+dice(6,8),0,hit+3)
                    # Magic Initiate (Wizard) Fire Bolt uses chosen primary stat.
                    return [e,e]
                nearseq=[volley(i) for i in range(3)] if warned else [[],volley(0),volley(1)]
                put("八环微元素插件·"+("咒火闪焰" if knows(cls,lv,"Spellfire Flare") else "护臂双戏法")+("（预警）" if warned else "（冷启）"),
                    nearseq,15,"八环魔咒武器同调1、职业+3法器同调1；需重复戏法时另用幻影师护臂。10–15尺，无近身射击劣势。"
                    +" 法位用完改戏法。术士天生术法占首轮附赠，咒火用动作。",
                    Access(1,gear=2,special=int(warned)),kit="插件／法器／护臂",conc=True)
        if cls in ("Barbarian","Fighter","Paladin","Ranger","Rogue","Monk","Warlock"):
            # No Rage or competing mark. Reckless works independently of Rage.
            n=1+int(lv>=5 and cls!="Rogue")+int(cls=="Fighter" and lv>=11)+int(cls=="Fighter" and lv>=20)+int(cls=="Warlock" and lv>=12)
            stat=7 if lv==20 and cls in ("Barbarian","Monk") else mod
            for warned in (False,True):
                surge=cls=="Fighter" and lv>=2
                if not warned and not sus and not surge:continue
                for vorpal in (False,True):
                    # Rogue/Monk use finesse/light scimitars: rogue has proficiency
                    # with martial finesse weapons; monk has martial light weapons.
                    light=cls in ("Monk","Rogue")
                    if cls=="Monk":face=(6,8,10,12)[step-1]
                    else:face=6 if light else 10
                    main=attack(dice(1,face)+dice(6,8)+(dice(1,8) if cls=="Paladin" and lv>=11 else [])+
                                ([] if vorpal else dice(3,6)),stat+3+(pb if lv>=4 and not light else 0),pb+stat+3,
                                edge=(cls=="Barbarian" and lv>=2) or (cls=="Rogue" and lv>=3),
                                elf=cls=="Rogue" and lv>=4,weapon="main",nat=30 if vorpal else 5,
                                vorpal=vorpal,tattoo=True,first=dice((lv+1)//2,6) if cls=="Rogue" else [],sneakAdv=cls=="Rogue")
                    seq=[]
                    for i in range(3):
                        if not warned and i==0 and not surge:
                            seq.append([]);continue
                        attacks=n*(2 if surge and i==(0 if warned else 1) and (warned or lv>=17) else 1)
                        row=[main]*attacks
                        if cls=="Monk":
                            row += [attack(dice(1,face)+dice(6,8),stat,pb+stat,weapon="unarmed")]*(1+int(lv>=2)+int(lv>=10))
                        seq.append(row)
                    put(("斩首" if vorpal else "龙怒")+"主武器／血怒刺青＋八环插件"+("（预警）" if warned else "（冷启）"),seq,5 if light else 10,
                        "同调三件；本体专注CME、不狂暴或开猎人印记，野蛮人可独立鲁莽。刺青最多10充能。武僧额外徒手不承受武器附魔。",
                        Access(1,gear=2,special=int(warned)),kit="主武器／插件／刺青",conc=True)
    if not near and not aoe and cls=="Warlock":
        for g in (1,2):
            if g==1 and tier(lv)<3:continue
            f=3 if g==2 else 0
            for hexed in (False,True):
                h=attack(dice(1,10)+(dice(1,6) if hexed else []),mod if lv>=2 else 0,hit+f,count=step,cantrip=True)
                turns=[[h] if hexed and i==0 else [h,h] for i in range(3)]
                put("幻影师护臂·魔能爆"+("＋诅咒" if hexed else ""),turns,90 if hexed else 120,
                    "每轮动作与附赠施放相同戏法；首轮施诅咒则无第二次。极限另握+3契约权杖。",
                    Access(gear=g),kit="魔能爆／护臂",conc=hexed)
    return out
