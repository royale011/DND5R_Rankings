"""Additional independent actors, genuine multi-target effects and controlled objects."""
from ..model import Access, Route, attack, auto, budget, dice, proficiency, save, spell_data
from .adoption import mod_for,slot_owner
from .full_helpers import fallback
from .transformation_forms import ZH,cr,monsters,moves,strike


def actor(e):
    result={k:v for k,v in e.items() if k not in ("ownerForm","selfForm","weapon","cantrip")}
    return dict(result,pet=True,deployedActor=True)


def object_forms(cls,level,lane,spec):
    from .transformation import access_to,paid
    if level<17 or lane.endswith("burst") or not access_to(cls,level,spec,"True Polymorph") or not paid(cls,level,spec,"True Polymorph",9,False):return []
    area=lane.endswith("aoe");near=lane.startswith("close");out=[]
    # Portable character-owned objects are generally not Large or Huge. Never
    # infer a free giant from a carried coin: object cannot be worn or carried.
    candidates={"Cloud Giant","Fire Giant","Young Blue Dragon","Giant Ape","Giant Scorpion","Hippopotamus"}
    for m in moves(lane):
        if m.monster not in candidates or cr(monsters()[m.monster])>9:continue
        if near and area:continue
        for warned in (0,1):
            turns=[]
            for i in range(3):
                row=[actor(e) for e in m.turn(i>0)]
                if (i or warned) and not area:row.append(fallback(level))
                turns.append(row)
            out.append(Route("完全变形术·物化"+ZH[m.monster]+("（预先造物）" if warned else "（当场）"),
                             turns,Access(1,special=1),5 if near else min(m.reach,80 if not area else 120),
                             "一件未穿戴／持用、体型至少等于新生物的实物。动作在30尺内变形，CR≤9；新生物紧接本人回合后依令行动。"
                             "两场需在同一小时控制期内；满一小时后失去指挥权。远程投射还须物体、召唤物移动与目标射程能衔接。",
                             "本职造物",conc=True,occupied=0 if warned and area else 1/3 if area else 1))
    if not near:
        # The no-spells clause is specifically in Creature into Creature.
        # A suitable Small/Medium nonmagical object can become an XMM Mage,
        # whose own spellcasting action has real daily limits and real components.
        if area:
            fire=actor(save(dice(9,6),14,"dex",targets=3))
            cold=actor(save(dice(8,8),14,"con",targets=3))
            actor_turns=[[fire],[fire],[cold]]
        else:
            ray=actor(dict(strike("Mage","Arcane Burst"),count=3))
            actor_turns=[[ray] for _ in range(3)]
        turns=[row+([fallback(level)] if i and not area else []) for i,row in enumerate(actor_turns)]
        out.append(Route("完全变形术·物化法师",turns,Access(1,special=1),60 if area else 80,
                         "把未被穿戴／持用的小型或中型实物变为相应体型的XMM法师，备好施法材料。其法术／攻击全在其自身回合。"
                         "两次四环火球、一次寒冰锥为单场每日库存；持续法师射线不耗次数。超过一小时失去指挥。","本职造物",conc=True,
                         occupied=1/3 if area else 1))
    return out


SPIRITS=(
    # spell, Chinese label, base rank, slot-scaled attack, form bonus, material
    ("Summon Aberration","异怪召唤术",4,1,8,3,400),
    ("Summon Elemental","元素召唤术",4,1,10,4,400),
    ("Summon Fiend","邪魔召唤术",6,2,6,3,600),
    ("Summon Shadowspawn","暗影衍体召唤术",3,1,12,3,300),
)


def summon_routes(cls,level,lane,spec):
    from .transformation import access_to
    near=lane.startswith("close");area=lane.endswith("aoe");sus=lane.endswith("sustained")
    count=2 if area and near else 3 if area else 1
    n=3 if sus or area else 1
    mod=mod_for(cls,level,spec);hit=mod+proficiency(level);dc=8+hit;out=[]
    for name,label,minrank,nd,face,flat,gold in SPIRITS:
        if not access_to(cls,level,spec,name):continue
        for spend in (0,1):
            repeat=n==3 or not spend
            slots=budget(slot_owner(cls,spec),level,repeat)
            arcanum=cls=="Warlock" and minrank==6 and level>=11
            rank=minrank if arcanum else max(slots,default=0)
            if rank<minrank:continue
            gate=int(arcanum and repeat) # two combats within one casting's hour
            note=(f"本人用{rank}环"+("秘奥选定法术" if arcanum else "位")+
                  f"和{gold} GP可复用材料。灵体紧随本人回合行动，三轮只占一次启动主动作；独立攻击不归本人首回合。")
            if n==1 or area:
                if not near and name=="Summon Fiend" and (spend or not arcanum):
                    # This is *not* the spirit's own turn. Voluntarily ending
                    # concentration during the caster's turn immediately triggers
                    # its on-spell-end trait. No spirit attacks added to that turn.
                    e=save(dice(2,10),dc,"dex",flat=rank,targets=count,deployedActor=True,ownerTurnTrigger=True)
                    out.append(Route(label+"·散咒触发恶魔亡爆",[[e]],Access(spend),90,note+
                                     "选恶魔形态。本人回合施法后立即结束专注，10尺发散2d10+环阶；灵体来不及另打一轮。","施法"))
                if n==1:continue
            if area:
                if name=="Summon Aberration" and not near:
                    tick=save(dice(2,6),dc,"wis",half=False,targets=count,deployedActor=True,pet=True)
                    out.append(Route(label+"·夺心形态低语灵光",[[tick] for _ in range(3)],Access(spend,special=gate),90,
                                     note+"灵体出现在敌群附近。每次灵体回合开始时，距灵体5尺内逐人豁免；纯单体拳击不并群伤。","施法",conc=True,occupied=1/3))
                continue
            attack_event=actor(attack(dice(nd,face),flat+rank,hit,count=rank//2))
            extra=[]
            if name=="Summon Aberration":
                extra=[actor(save(dice(2,6),dc,"wis",half=False))]  # mind-flayer psychic slam and aura
            for warned in (0,1):
                turns=[]
                for i in range(3):
                    row=[attack_event,*extra]
                    if i or warned:row=row+[fallback(level,near)]
                    turns.append(row)
                out.append(Route(label+"＋本人戏法"+("（预召）" if warned else "（冷启）"),turns,
                                 Access(spend,special=max(warned,gate)),5 if near else 60,
                                 note+"近距路线须本人使用接触距离的武器戏法；远距路线把精魄投放到敌侧。","施法",conc=True))
    if not area and sus and access_to(cls,level,spec,"Summon Greater Demon"):
        # The spell explicitly grants a first command before the demon's first
        # end-of-turn Charisma save. Later hostile turns are never unconditional
        # DPR. This guaranteed-first-turn witness omits all uncertain later hits.
        for spend in (0,1):
            pool=budget(slot_owner(cls,spec),level,True)
            if not pool or pool[0]<4:continue
            for monster,needed,sequence in (("Barlgura",4,(("Thrash",2),("Tormenting Bite",1))),
                                          ("Chasme",5,(("Proboscis",1),)),
                                          ("Hezrou",7,(("Rend",3),))):
                if pool[0]<needed:continue
                controlled=[actor(dict(strike(monster,a),count=q)) for a,q in sequence]
                turns=[[],[fallback(level,near),*controlled],[fallback(level,near)]]
                out.append(Route("高等恶魔召唤术·"+monster+"首道命令",turns,Access(spend),5 if near else 60,
                                 "召唤物独立先攻。到第二轮结束已获得一个真实受控回合，仅计首次命令的攻击。每个恶魔回合结束做魅力豁免，"
                                 "成功即失控，之后攻击最近非恶魔；本见证不假定真名或把失控攻击计入。血圈另需合格材料。","施法",conc=True))
    return out
