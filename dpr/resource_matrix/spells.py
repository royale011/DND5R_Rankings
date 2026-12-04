"""Spells with explicitly modeled delivery, spell lists and slot schedules."""
from functools import lru_cache
from .subclasses.new_spells import extra_blasts, PERSIST
from .model import (Access, Route, attack, auto, budget as class_budget, cantrip, dice, knows as class_knows,
                    primary, proficiency, repeated, save, spell_data)

# Name, save, base number/sides, additional dice per slot, radius/reach class.
# Local-area routes require the caster to come within 15 ft. Far routes retain
# the range in feet at which this particular itinerary can actually operate.
AREAS = (
    ("Dragon's Breath","dex",3,6,1,15), ("Burning Hands","dex",3,6,1,15), ("Thunderwave","con",2,8,1,15),
    ("Arms of Hadar","str",2,6,1,10), ("Thunder Step","con",3,10,1,10), ("Spirit Guardians","wis",3,8,1,15),
    ("Conjure Woodland Beings","wis",5,8,1,10), ("Cacophonic Shield","con",3,6,1,10),
    ("Tasha's Caustic Brew","dex",2,4,2,30), ("Laeral's Silver Lance","str",3,10,1,120),
    ("Spellfire Storm","con",4,10,1,60), ("Shatter","con",3,8,1,60), ("Moonbeam","con",2,10,1,120), ("Insect Plague","con",4,10,1,300), ("Fireball","dex",8,6,1,150),
    ("Lightning Bolt","dex",8,6,1,100), ("Erupting Earth","dex",3,12,1,120),
    ("Conjure Barrage","dex",5,8,1,60), ("Conjure Volley","dex",8,8,0,150),
    ("Flame Strike","dex",10,6,2,60), ("Fire Storm","dex",7,10,0,150),
    ("Synaptic Static","int",8,6,0,120), ("Circle of Death","con",8,8,2,150),
    ("Cone of Cold","con",8,8,1,60), ("Chain Lightning","dex",10,8,0,150),
    ("Destructive Wave","con",10,6,0,30), ("Conjure Celestial","dex",6,12,1,90),
    ("Conjure Animals","dex",3,10,1,60), ("Sunburst","con",12,6,0,150),
    ("Psychic Scream","int",14,6,0,90), ("Meteor Swarm","dex",40,6,0,5280),
    ("Jallarzi's Storm of Radiance","con",4,10,2,120),
    ("Abi-Dalzim's Horrid Wilting","con",12,8,0,150),
)
ONGOING={"Spirit Guardians","Conjure Woodland Beings","Cacophonic Shield","Conjure Animals",
         "Conjure Celestial","Jallarzi's Storm of Radiance","Insect Plague","Moonbeam","Spellfire Storm","Hunger of Hadar"}
ONGOING = ONGOING | PERSIST
SINGLE=(("Inflict Wounds","con",2,10,1,5),
        ("Dissonant Whispers","wis",3,6,1,60), ("Blight","con",8,8,1,30),("Harm","con",14,6,0,60),
        ("Disintegrate","dex",10,6,3,60),("Finger of Death","con",7,8,0,60))
SUMMONS=(("Summon Beast",8,4),("Summon Fey",6,3),("Summon Undead",4,3),
         ("Summon Construct",8,4),("Giant Insect",10,3),("Summon Celestial",6,2),("Summon Dragon",6,4))
NAMES={
"Burning Hands":"燃烧之手","Thunderwave":"雷鸣波","Arms of Hadar":"哈达之臂","Spirit Guardians":"灵体卫士",
"Conjure Woodland Beings":"咒唤林地卫士","Cacophonic Shield":"震音护盾","Shatter":"粉碎音波","Fireball":"火球术",
"Lightning Bolt":"闪电束","Erupting Earth":"地脉喷发","Conjure Barrage":"箭雨术","Conjure Volley":"万箭齐发",
"Flame Strike":"焰击术","Fire Storm":"火焰风暴","Synaptic Static":"突触震爆","Circle of Death":"死亡法阵",
"Cone of Cold":"寒冰锥","Chain Lightning":"连锁闪电","Destructive Wave":"破坏波","Conjure Celestial":"天界光柱",
"Conjure Animals":"咒唤兽群","Sunburst":"阳炎爆","Psychic Scream":"心灵尖啸","Meteor Swarm":"流星爆",
"Jallarzi's Storm of Radiance":"贾拉兹光耀风暴","Abi-Dalzim's Horrid Wilting":"凋死术","Inflict Wounds":"致伤术",
"Blight":"枯萎术","Harm":"重伤术","Disintegrate":"解离术","Finger of Death":"死亡一指",
"Summon Beast":"野兽召唤术","Summon Fey":"妖精召唤术","Summon Undead":"不死生物召唤术",
"Summon Construct":"构装召唤术","Giant Insect":"巨虫术","Summon Celestial":"天界召唤术","Summon Dragon":"龙类召唤术",
}


def spell_routes(cls,lv,lane,one_fight=False,*,extra_spells=(),casting_modifier=None,slot_class=None):
    def knows(owner, level, name):
        return name in extra_spells or class_knows(owner, level, name)
    def budget(owner, level, repeat):
        return class_budget(slot_class or owner, level, repeat)
    near=lane.startswith("close")
    sus=lane.endswith("sustained")
    aoe=lane.endswith("aoe")
    count=2 if near and aoe else 3 if aoe else 1
    pb,mod,step=proficiency(lv),primary(lv),cantrip(lv)
    caster=cls in ("Wizard","Cleric","Druid","Sorcerer","Warlock","Bard","Artificer")
    native_spell=bool(budget(cls,lv,False))
    if cls=="ValorTurret":
        caster=lv>=2;mod=3+int(lv>=7)+int(lv>=11)
    if cls=="EldritchKnight":
        caster=lv>=3;mod=3+int(lv>=12)+int(lv>=16)
    casting=mod if caster else 3
    if casting_modifier is not None:
        casting=casting_modifier
    atk,dc=pb+casting,8+pb+casting
    innate=cls=="Sorcerer"
    dc+=int(innate)
    src=spell_data()
    out=[]
    current_spend=0
    def add(name,turns,reach,ledger,*,access=None,conc=False,kit="施法",boon=True,occupied=1.,portable=False):
        if access is None:access=Access(current_spend)
        if near!=(reach<=15):
            return
        if any(e.get("targetEnd") for turn in turns for e in turn):
            from .drops import target_after_owner
            # The first two targets' turns fall before our next action in either
            # initiative order. At the last round's edge only a later foe ticks.
            last=len(turns)-1
            turns=[[dict(e,triggerChance=target_after_owner(lv,lane)) if i==last and e.get("targetEnd")
                    else e for e in turn] for i,turn in enumerate(turns)]
        out.append(Route(name,turns,access,reach,ledger,kit,boon=boon,conc=conc,occupied=occupied,portable_area=portable))
    wbonus=int(cls=="Artificer" and lv>=2)+int(cls=="Artificer" and lv>=10)
    rider=dice(1+int(lv>=(14 if cls=="Cleric" else 15)),8) if cls in ("Cleric","Druid") and lv>=7 else []
    stick=dice(2,6) if step==4 else dice(1,(8,10,12)[step-1])
    blade=attack(stick+dice(step-1,8)+rider,casting,atk,weapon="main",cantrip=True)
    arrow=attack(dice(1,10 if cls in ("Cleric","Druid") else 8)+dice(step-1,6)+rider,
                 casting+wbonus,atk+wbonus,weapon="main",cantrip=True,edge=innate)
    bolt=attack(dice(step,10),0,atk,edge=innate,cantrip=True)
    # A slot-free secondary weapon for the Haste action; it does not cast True Strike.
    fallback=blade if near else arrow
    if caster and not aoe:
        reach=5 if near else 80
        add("橡棍刀法" if near else "克敌先击",repeated([fallback]) if sus else [[fallback]],reach,
            "近距附赠橡棍术＋动作轰雷剑，远程克敌先击；需要的法表用起源专长取得。",kit="武器戏法")
        if not near and knows(cls,lv,"Fire Bolt"):
            add("火焰箭",repeated([bolt]) if sus else [[bolt]],120,"动作施法；术士可同轮附赠天生术法。")
    if aoe:
        for name,reach,stat in (("Word of Radiance",5,"con"),("Thunderclap",5,"con"),("Sword Burst",5,"dex"),("Acid Splash",60,"dex")):
            ok=knows(cls,lv,name) or (cls=="Paladin" and lv>=2 and name=="Word of Radiance") or (cls=="Ranger" and lv>=2 and name=="Thunderclap")
            # Sword Burst/Acid Splash are also genuine wizard Magic Initiate choices.
            if not ok and name not in ("Sword Burst","Acid Splash","Word of Radiance"): continue
            actual=casting if ok else (mod if caster else 2)
            e=save(dice(step,6),8+pb+actual+(innate and ok),stat,half=False,targets=count)
            add(name,[ [e] ],reach,"动作，范围内每名敌人独立豁免；5尺半径酸液容纳三名紧邻的中型敌人。",
                access=Access(build=int(not ok)),kit="职业戏法" if ok else "法术学徒",portable=not ok)
        if near:
            ok=knows(cls,lv,"Green-Flame Blade")
            ability=mod
            # Caster uses a Shillelagh club; martial uses own STR/DEX and a separate casting stat for the jump.
            base=attack((stick if caster else dice(1,8))+dice(step-1,8)+rider,ability,pb+ability,weapon="main",
                        link=dict(kind="splash",dice=dice(step-1,8),flat=casting if caster else 2))
            add("翠炎剑·命中并跳火",[[base]],5,"动作，一次武器命中才跳到相邻第二个目标，首击与跳火分开截断。",
                access=Access(build=int(not ok)),kit="武器戏法",portable=not ok)
        breath=save(dice(step,10),8+pb+2,"dex",targets=count)
        add("龙裔吐息",[[breath]],15 if near else 30,"攻击动作替换一击，近距15尺锥／远程30尺直线，每长休熟练次。",
            access=Access(build=1),kit="龙裔",portable=True)
    if cls=="Warlock" and not aoe:
        bonus=mod if lv>=2 else 0
        for active in (False,True):
            if near and (not active or lv<5):continue
            if not near or lv>=5:
                rider=dice(2 if lv>=9 else 1,8) if near and active else (dice(1,6) if active else [])
                if sus and active and not budget(cls,lv,True):continue
                eb=attack(dice(1,10)+rider,bonus,atk,count=step,cantrip=True)
                turns=repeated([eb]) if sus else [[eb]]
                add("魔能爆"+("·魂灵环绕" if near else "·脆弱诅咒" if active else ""),turns,10 if near else 90 if active else 120,
                    "一次动作放全部射束；增伤法术在首轮另占附赠与专注。",conc=active,kit="魔能爆")
    if not native_spell:
        return out
    # Innate Sorcery requires a BA. It is active on the casting turn of action spells.
    @lru_cache(None)
    def blasts(rank,which_near):
        out=[]
        for name,stat,num,face,grow,reach in (*AREAS,*SINGLE):
            if name not in src or not knows(cls,lv,name) or (reach<=15)!=which_near:continue
            base=src[name][0]["level"]
            if base>rank:continue
            if aoe and (name,stat,num,face,grow,reach) in SINGLE:continue
            e=save(dice(num+(rank-base)*grow,face),dc-int(innate and name=="Dragon's Breath"),stat,half=name not in ("Disintegrate","Conjure Animals","Tasha's Caustic Brew"),
                   targets=count,flat=40 if name=="Disintegrate" else 30 if name=="Finger of Death" else 0)
            out.append((name,reach,[e]))
        if not which_near:
            if rank>=2 and knows(cls,lv,"Cloud of Daggers"):
                # A 5-ft cube covers one standard occupied grid square in this
                # reference formation; the baseline requires two distinct victims for AoE.
                if not aoe:out.append(("Cloud of Daggers",60,[auto(dice(2*rank,4))]))
            if rank>=3 and knows(cls,lv,"Hunger of Hadar"):
                # Start-of-turn cold plus end-of-turn acid only for the stationary
                # reference formation; classify/reprice concentration explicitly.
                out.append(("Hunger of Hadar",150,[auto(dice(rank-1,6),targets=count),save(dice(2,6),dc,"dex",half=False,targets=count)]))
            if rank>=4 and knows(cls,lv,"Ice Storm"):
                out.append(("Ice Storm",300,[save(dice(2+rank-4,10)+dice(4,6),dc,"dex",targets=count)]))
            if rank>=5 and knows(cls,lv,"Steel Wind Strike"):
                out.append(("Steel Wind Strike",30,[attack(dice(6,10),0,atk,edge=innate,target=t) for t in range(count)]))
            if not aoe:
                for name,face,num,amount in (("Spellfire Flare",10,2,rank),("Scorching Ray",6,2,rank+1),
                                              ("Guiding Bolt",6,rank+3,1)):
                    if knows(cls,lv,name) and src[name][0]["level"]<=rank:
                        out.append((name,60 if name=="Spellfire Flare" else 120,
                                    [attack(dice(num,face),0,atk,count=amount,edge=innate)]))
                if knows(cls,lv,"Magic Missile"):
                    out.append(("Magic Missile",120,[auto(dice(rank+2,4),rank+2)]))
                if rank>=9 and knows(cls,lv,"Power Word Kill"):
                    out.append(("Power Word Kill",60,[auto(dice(12,12))]))  # high-level reference victims >100 HP
            if knows(cls,lv,"Ice Knife"):
                # Primary 1d10 attack; explosion happens even if the initial attack misses.
                out.append(("Ice Knife",60,[attack(dice(1,10),0,atk,edge=innate),
                                            save(dice(rank+1,6),dc,"dex",half=False,targets=count)]))
        out.extend(extra_blasts(rank,which_near,count,atk,dc,innate,lambda n: knows(cls,lv,n),lv,cls,sus))
        return [(nm,rng,[dict(e,castSpell=nm) for e in seq]) for nm,rng,seq in out]

    def add_pet(turns,reach):
        if cls!="Artificer" or lv<5: return turns
        # Long-lived ally bought with one prior-day spell and a 100 gp reusable gem.
        rank=budget(cls,lv,False)[0]
        pet=attack(dice(1,6),rank,atk,pet=True)
        return [list(turn)+[pet] for turn in turns]

    # Burst/AoE ordinary slot can be paid in both combats, extra may be once per day.
    # Mystic Arcanum is distinct; this one chosen spell must be of its printed level.
    for spend in (0,1):
        current_spend=spend
        pool=budget(cls,lv,(sus and not one_fight) or not spend)
        if not pool:continue
        rank=pool[0]
        arcanum=(5+(lv-9)//2 if cls=="Warlock" and lv>=11 and spend and not sus else 0)
        for r in sorted({rank, *range(6,arcanum+1)}):
            for name,reach,seq in blasts(r,near):
                if r>rank and src[name][0]["level"]!=r:continue
                label=NAMES.get(name,name)+f"（{r}环）"
                if aoe and name in ONGOING:
                    # Cast once. On R2/R3 the area is moved with the caster or
                    # the target ends its turn inside. One tick per foe per round.
                    add(label+"·三轮自行维持",repeated(seq),reach,
                        "首轮动作施法；以后移动光环或敌人在区域内结束回合。每轮一次，后两轮主动作可另用。",
                        access=Access(spend),conc=True,occupied=1/3)
                    if spend and len(pool)>=3:
                        for extra,dist,second in blasts(pool[1],near):
                            if extra in ONGOING or (src[extra][0]["duration"][0].get("concentration") and extra!="Delayed Blast Fireball"):continue
                            third=next((a for nm,_,a in blasts(pool[2],near) if nm==extra),None)
                            if third:
                                add(label+"＋"+NAMES.get(extra,extra)+"·三轮",[seq,seq+second,seq+third],min(dist,reach),
                                    f"首轮启动、后两轮另施瞬发范围法术，每场用位{list(pool[:3])}。",access=Access(1),conc=True)
                if not sus:
                    add(label,[seq] if aoe else add_pet([seq],reach),reach,"动作施法；范围每个目标独立豁免。"+("秘奥选定该环原生法术。" if r>rank else ""),
                        access=Access(spend),conc=bool(src[name][0]["duration"][0].get("concentration")) and name!="Delayed Blast Fireball")
                elif name in ONGOING:
                    add(label+"＋武器戏法",add_pet([seq,seq+[fallback],seq+[fallback]],reach),min(reach,80) if not near else reach,
                        "首轮施法，以本人移动／目标回合末每轮一次兑现；后两轮再用武器戏法。",
                        access=Access(spend),conc=True)
                elif spend:
                    # All three repeated casts must be affordable in both fights.
                    if len(pool)>=3:
                        configs=[]
                        for rr in pool[:3]:
                            match=next((a for nm,_,a in blasts(rr,near) if nm==name),[fallback])
                            configs.append(match)
                        add(label+"·三轮分摊法术位",add_pet(configs,reach),reach,"两场分别取得配对法术位，同名法术若低环无法施放即改武器戏法。",access=Access(1))
                elif not aoe:
                    add(label+"＋两轮戏法",add_pet([seq,[fallback],[fallback]],reach),min(reach,80),
                        "一次可重复支付的普通法术加两个无位回合。",conc=bool(src[name][0]["duration"][0].get("concentration")) and name!="Delayed Blast Fireball")
        if one_fight and sus and spend and not aoe and len(pool)>=3:
            from .model import targets
            from .engine import rough
            target=targets()[lv,lane.replace("sustained","burst")]
            selected=[];labels=[];reaches=[]
            for rank_i in pool[:3]:
                available=[(nm,dist,actions) for nm,dist,actions in blasts(rank_i,near) if nm not in ONGOING]
                if not available:break
                name_i,dist_i,actions=max(available,key=lambda option:rough(Route("比较",[option[2]]),target))
                selected.append(actions);labels.append(f"{NAMES.get(name_i,name_i)}{rank_i}");reaches.append(dist_i)
            if len(selected)==3:
                add("单战连续法术／"+"→".join(labels),selected,min(reaches),"每轮一个动作、一个实际法术位；仅本战可用。",access=Access(1))
        if aoe:
            if not near and knows(cls,lv,"Hail of Thorns"):
                h=attack(dice(1,8),mod,pb+mod+int(lv>=2)*2,weapon="main",
                         link=save(dice(rank,10),dc,"dex",targets=count))
                # First successful ranged attack can trigger it. Only the triggering
                # shot contributes to the area benchmark; misses may be retried.
                h["triggerOnly"]=True;h["count"]=1+int(lv>=5)
                add("棘雹术",[[h]],150,"攻击动作，第一发命中后才用附赠施法。余下的纯单体攻击不计群伤。",access=Access(spend))
            if not near and cls=="Artificer" and lv>=11:
                shard=next((a for nm,_,a in blasts(3,False) if nm=="Shatter"),None)
                # Other real Artificer area spell: Catapult is a single target; do not turn it into AoE.
                if shard:add("储法物品·粉碎音波",[shard],60,"一次魔法动作激活；同件物品在本次使用者下回合前不能再用。",access=Access(spend))
            continue
        # Summoner acts and maintains concentration, creature acts immediately after.
        for name,face,flat in SUMMONS:
            if not knows(cls,lv,name) or src[name][0]["level"]>rank:continue
            nd=2 if name in ("Summon Fey","Summon Celestial","Summon Undead") else 1
            pet=[attack(dice(nd,face),rank+flat,atk,pet=True,count=rank//2)]
            if name=="Summon Dragon":pet+=[save(dice(2,6),dc,"dex",pet=True,deployedActor=True)]
            reach=5 if near else min(80,src[name][0]["range"]["distance"].get("amount",60))
            if near and not sus:continue  # pure remote summoning is not a melee opener
            seq=[pet,pet+[fallback],pet+[fallback]]
            add(NAMES[name]+("＋近身刀法" if near else "＋克敌"),add_pet(seq if sus else [pet],reach),reach,
                f"动作召唤，专注；召唤物当轮及以后行动。本人后两轮戏法，{rank}环，材料见法术。",conc=True)
            if sus and spend and len(pool)>=3 and not near:
                for spell in ("Spellfire Flare","Blight","Harm","Flame Strike","Guiding Bolt"):
                    actions=[next((a for nm,_,a in blasts(rr,False) if nm==spell),None) for rr in pool[1:3]]
                    if all(actions):
                        add(NAMES[name]+"＋"+NAMES.get(spell,spell),add_pet([pet,pet+actions[0],pet+actions[1]],reach),
                            min(reach,src[spell][0]["range"]["distance"].get("amount",60)),
                            f"每场法术位 {list(pool[:3])}，召唤物命中独立。",access=Access(1),conc=True)
        if knows(cls,lv,"Bigby's Hand") and rank>=5 and (sus or not near):
            fist=attack(dice(5+2*(rank-5),8),0,atk,edge=innate)
            seq=[[fist],[fist,fallback],[fist,fallback]]
            add("毕格比之手＋武器戏法",add_pet(seq if sus else [[fist]],5 if near else 80),5 if near else 80,
                "首轮动作施法，施放时可挥拳；后两轮附赠挥拳并以动作施放戏法。",conc=True)
            if sus and spend and not near and len(pool)>=3 and knows(cls,lv,"Spellfire Flare"):
                seq=[[fist]]+[[fist,attack(dice(2,10),0,atk,count=r,edge=innate)] for r in pool[1:3]]
                add("魔手＋咒火闪焰",seq,60,f"每场法术位 {list(pool[:3])}；后续魔手用附赠。",access=Access(1),conc=True)
        if near and sus and spend and knows(cls,lv,"Conjure Minor Elementals") and knows(cls,lv,"Scorching Ray") and len(pool)>=3 and rank>=4:
            seq=[[]]+[[attack(dice(2,6)+dice(rank-2,8),0,atk,count=r+1)] if r>=2 else [fallback] for r in pool[1:3]]
            add("咒唤微元素群＋灼热射线",seq,15,f"首轮动作启动；后两轮在10–15尺射线。每场位 {list(pool[:3])}。",access=Access(1),conc=True)
        if knows(cls,lv,"Animate Objects") and rank>=5 and (sus or not near):
            # Large + smaller objects is conditional on the props. Five coins or
            # other carried objects dropped before casting meet the small branch.
            small=attack(dice(rank-4,4),3,atk,pet=True,count=casting)
            ordinary=[[small],[small,fallback],[small,fallback]]
            add("活化物体·小型物件",ordinary if sus else [[small]],5 if near else 60,
                f"动作{rank}环施法并附赠下令；物体紧随本人行动。最多{casting}件未被持用的非魔法小物件，后续附赠指挥。",conc=True)
        if sus and knows(cls,lv,"Spirit of Death") and rank>=4:
            reach=5 if near else 60
            scythe=attack(dice(1,8),rank+3,atk,edge=True,count=rank//2,pet=True)
            add("死神灵体·标记后收割",[[scythe],[fallback,scythe],[fallback,scythe]],reach,
                f"{rank}环动作、专注、可重用400GP镀金纸牌。灵体附赠附身10尺内的同一目标，以优势挥镰，施法者第二轮起可另用动作。",conc=True)
        if not near and knows(cls,lv,"Sticks to Snakes") and rank>=4:
            number=4+2*(rank-4)
            units=[attack(dice(1,4)+dice(1,6),2,4,pet=True,target=j%count) for j in range(number)]
            turns=[units] if not sus else [units,[*units,fallback],[*units,fallback]]
            add("化杖为蛇／随身木料",turns,35,
                f"实际支付{rank}环位、专注、一个动作和每轮附赠，{number}条毒蛇紧随施法者行动。自备松手的非魔法木条，首轮30尺移动与5尺触及。后续动作与附赠分别扣账。",conc=True)
            add("化杖为蛇／已查实目标旁木料",turns,90,
                f"预警场确认目标旁有{number}件未持用非魔法木料。共享指令，不从敌人手里无豁免取得物体。",access=Access(spend,special=1),conc=True)
        if near and knows(cls,lv,"Vampiric Touch") and rank>=3:
            a=attack(dice(rank,6),0,atk,edge=innate)
            add("吸血鬼之触",repeated([a]) if sus else [[a]],5,"施法当轮及后续魔法动作作一次近战法术攻击。",conc=True)
        if near and knows(cls,lv,"Flame Blade") and rank>=2:
            flame=attack(dice(rank+1,6),casting,atk)
            add("火焰刀",repeated([flame]) if sus else [[flame]],5,"附赠造刀，动作挥击，持续专注。",conc=True)
        if near and knows(cls,lv,"Polymorph") and lv>=7 and rank>=4 and sus:
            ape=[attack(dice(3,10),6,9,count=2)]
            add("变形术·巨猿", [[],ape,ape],10,"首轮动作变形；第2、3轮各两拳；无传奇动作、无角色恩惠。",conc=True,boon=False)
    current_spend=0
    if cls=="Artificer" and lv>=5 and not aoe:
        reach=5 if near else 80
        petreach=30 if not near else reach
        turns=add_pet(repeated([fallback]) if sus else [[fallback]],petreach)
        add("人工生命仆从＋武器戏法",turns,petreach,"永久仆从自上一日施法；要求100 GP 宝石及存活。",kit="仆从／武器戏法")
    if not aoe and cls in ("Bard","Sorcerer","Wizard","Warlock") and lv>=17 and not sus and knows(cls,lv,"Blade of Disaster"):
        blade9=attack(dice(10,6),0,atk,crit=18,count=2)
        add("灾厄之刃＋武器戏法",[[blade9,(attack(dice(1,6)+dice(step-1,6),casting,atk,weapon="main",cantrip=True) if near else dict(fallback,edge=False))]],5 if near else 60,"附赠9环灾厄之刃两击＋动作戏法；不能再用附赠启动天生术法或橡棍。",access=Access(1),conc=True)
    return out
