"""Cleave (PHB 2024, p. 214): a real second attack, once per attacker per turn."""
from copy import deepcopy
from dataclasses import replace
from functools import lru_cache
from .resource_matrix.model import Access,Route,attack,budget,dice,primary,proficiency,save

WEAPONS={"Greataxe":(12,5,"cleave_axe"),"Halberd":(10,10,"cleave_pole")}
RANGE_FLAGS=("cleave_pair5","cleave_pair10","cleave_pair15")
WEAPON_FLAGS=("cleave_axe","cleave_pole")
NAMES={"cleave_axe":"本次训练并携带横扫巨斧","cleave_pole":"本次训练并携带横扫戟",
       "cleave_pair5":"双敌相距五尺且五尺触及可届","cleave_pair10":"双敌相距五尺且十尺触及可届",
       "cleave_pair15":"双敌相距五尺且十五尺触及可届","cleave_pair20far":"从二十尺起点安置远距近战横扫",
       "hunter_horde":"上次休息已选择破敌如潮","hunter_colossus":"上次休息已选择巨像屠夫",
       "hunter_ranged_pair":"远程阵形存在相距五尺的第二敌人"}
def range_flag(reach):
    return "cleave_pair5" if reach<10 else "cleave_pair10" if reach<15 else "cleave_pair15"

def cleave_route(name,opening,ability_modifier,attempts,reach,*,weapon,secondary=None,access=Access(),
                 tags=(),ledger="",mastered=True,adjacent=True,both_in_reach=True,alternate_mastery_source=""):
    """Build one candidate. Call only for a legal Cleave weapon used in melee.

    opening is the actual first target weapon attack. secondary defaults to that
    weapon's roll, and callers may supply it separately where a spell/mark,
    once-per-turn rider or non-action attack changes what reaches the second foe.
    Supply a signed modifier only when it is part of the provided damage flat.
    """
    if not mastered or not adjacent or not both_in_reach:return None
    if attempts<1 or reach<5 or opening.get("kind")!="attack":raise ValueError("横扫需要一次合法的近战武器攻击")
    if weapon not in WEAPONS and not alternate_mastery_source:raise ValueError("须指定有横扫词条的实际武器或授予词条的原文")
    first=deepcopy(opening);second=deepcopy(secondary if secondary is not None else opening)
    if second.get("kind")!="attack":raise ValueError("横扫第二目标独立掷攻击检定")
    first.update(target=0,count=attempts,cleaveOpening=True,markOnly=True,weapon="main",weaponObject="main")
    second.update(target=1,count=1,cleaveSecond=True,weapon="main",weaponObject="main")
    second["flat"]-=max(0,ability_modifier)
    second["usesAbilityDamage"]=ability_modifier<0
    for e in (first,second):
        e["weaponType"]=weapon.lower()
        if e.get("mastery") in ("vex","graze","topple","push"):e.pop("mastery")
        e.pop("graze",None);e.pop("topple",None)
    condition="+".join(sorted(set(tags)))
    return Route(name,[[first,second]],access,reach,ledger,"横扫精通",occupied=0,deploy=condition,conditions=condition)

def geometry(variant="base"):
    # Two distinct Medium enemies around an attacker on the 5-ft square grid.
    # Of the 28 unordered pairs in the eight adjacent squares, 12 share a side
    # or corner, making them at most 5 ft apart under the printed grid option.
    side=(.25,.50,.75);mixtures=((.30,.20,.10,.40),(.35,.35,.15,.15),(.30,.45,.20,.05))
    i=0 if variant=="scarce" else 2 if variant in ("rich","extreme") else 1
    ring,column,deep,split=mixtures[i];move=side[i]
    base=ring*12/28
    short=base+column*move
    medium=base+column+deep*move
    long=base+column+deep
    return short,medium,long

def weapon_shares(cls,lv,spec,option,variant="base"):
    """A locked weapon at the table. Rare-rich varies acquisition, not proficiency."""
    name=getattr(spec,"name","") if lv>=3 else ""
    if option in ("shadow_pact","fey_pact"):return 0.,1.
    if cls=="EldritchKnight":cls="Fighter"
    if cls=="Paladin":
        from .resource_matrix.subclasses.paladin_paths import split_build,sheet_path
        from .resource_matrix.martial import paladin_style_sheet
        general,career=split_build(option)
        sheet=paladin_style_sheet(lv,sheet_path(career),tax_level=4 if general.split("+")[0]!="ordinary" else None)
        if "GWF" not in sheet["styles"] and "heavy" not in sheet["progressions"]:return 0.,0.
        axe,pole=.12,.42
    elif cls=="Barbarian":
        axe,pole=.46,.16
        if name=="Path of the Beast":axe*=.65;pole*=.65
    elif cls=="Fighter":
        axe,pole=.13,.27
        if name=="Arcane Archer":axe,pole=.025,.04
        if name=="Cavalier":axe,pole=.12,.39
    elif cls=="Ranger":
        axe,pole=.035,.065
        if name=="Demon Hunter":axe,pole=.015,.035
    elif cls=="Warlock" and lv>=4:axe,pole=.025,.045
    elif cls=="Bard" and name=="College of Valor" and lv>=4:axe,pole=.025,.045
    elif cls=="Artificer" and name=="Battle Smith" and lv>=4:axe,pole=.04,.055
    else:return 0.,0.
    scale=.65 if variant=="scarce" else 1.30 if variant in ("rich","extreme") else 1.
    return axe*scale,pole*scale

def condition_factors(owner,wanted,variant):
    cls,lv,spec,option=owner
    factors=[]
    if set(WEAPON_FLAGS)&wanted:
        a,b=weapon_shares(cls,lv,spec,option,variant)
        factors.append([(frozenset(),1-a-b),({"cleave_axe"},a),({"cleave_pole"},b)])
    if set(RANGE_FLAGS)&wanted:
        a,b,c=geometry(variant)
        factors.append([(frozenset(),1-c),({RANGE_FLAGS[2]},c-b),(set(RANGE_FLAGS[1:]),b-a),(set(RANGE_FLAGS),a)])
    if "cleave_pair20far" in wanted:
        _,_,p=geometry(variant)
        # At the specific 20-ft endpoint a reachable square for both foes and
        # an open attack ray still have to exist. The actual 60-ft fallback is
        # handled separately by the ordinary distance scorer.
        p*=.55 if variant=="scarce" else .85 if variant in ("rich","extreme") else .70
        factors.append([(frozenset(),1-p),({"cleave_pair20far"},p)])
    if wanted&{"hunter_horde","hunter_colossus"}:
        p=.25 if variant=="scarce" else .65 if variant in ("rich","extreme") else .45
        factors.append([({"hunter_horde"},p),({"hunter_colossus"},1-p)])
    if "hunter_ranged_pair" in wanted:
        p=.30 if variant=="scarce" else .70 if variant in ("rich","extreme") else .50
        factors.append([(frozenset(),1-p),({"hunter_ranged_pair"},p)])
    return factors

def require(route,*conditions):
    def combined(old):return "+".join(sorted(set(filter(None,(*old.split("+"),*conditions)))))
    return route.variant(deploy=combined(route.deploy),conditions=combined(route.conditions))

def official_routes(cls,lv,lane,spec=None,option="ordinary"):
    if not lane.endswith("aoe"):return []
    chassis="Fighter" if cls=="EldritchKnight" else cls
    near=lane.startswith("close");name=getattr(spec,"name","") if lv>=3 else ""
    native=cls in ("Fighter","EldritchKnight","Barbarian","Ranger","Paladin")
    feat_path=cls=="Warlock" or cls=="Bard" and name=="College of Valor" or cls=="Artificer" and name=="Battle Smith"
    if not native and not feat_path:return []
    pb=proficiency(lv);strength=7 if cls=="Barbarian" and lv==20 else primary(lv)
    general=option.split("@")[0].split("+")[0]
    from . import drop_pacts
    pact=general in drop_pacts.CHOICES
    tax=general!="ordinary" and not pact
    if feat_path and (not near or lv<(8 if tax else 4)):return []
    skills=None
    if cls=="Paladin":
        from .resource_matrix.subclasses.paladin_paths import split_build,sheet_path
        from .resource_matrix.martial import paladin_style_sheet
        general,career=split_build(option);paid=general.split("+")[0]!="ordinary"
        skills=paladin_style_sheet(lv,sheet_path(career),tax_level=4 if paid and not pact else None)
        if not any(weapon_shares(cls,lv,spec,option)):return []
        strength=skills["ability_mod"]
    n=1+int(lv>=5)+int(chassis=="Fighter" and lv>=11)+int(chassis=="Fighter" and lv==20)
    if skills is None and tax and cls in ("Ranger","EldritchKnight") and lv<(8 if cls=="EldritchKnight" else 12):
        strength-=1
    gwm="GWM" in skills["feats"] if skills is not None else lv>=(6 if tax and cls=="EldritchKnight" else 8 if tax else 4)
    gstyle="GWF" in skills["styles"] if skills is not None else chassis=="Fighter"
    if pact:
        pact_card=drop_pacts.sheet(cls,lv,general,spec)
        strength=pact_card["strength"];gwm=pact_card["gwm"];gstyle=pact_card["style"]
    magic=0
    if feat_path:
        # Weapon Master consumes the first available general feat. A heavy
        # pact weapon still needs Strength 13; the actual attack uses Charisma.
        # A Valor bard's separate Cleave attack is not another True Strike.
        strength=(3+int(lv>=(12 if tax else 8))+int(lv>=(16 if tax else 12))) if cls!="Bard" else 3+int(lv>=16)
        magic=int(cls=="Artificer")
        gwm=lv>=(19 if tax else 16)
        n=1+int(lv>=(6 if cls=="Bard" else 5))+int(cls=="Warlock" and lv>=12)
    rage=(2+int(lv>=9)+int(lv>=16)) if cls=="Barbarian" else 0
    edge=cls=="Barbarian" and lv>=2
    radiant=dice(1,8) if cls=="Paladin" and lv>=11 else []
    modes=[("",[],False)]
    if cls=="Paladin":
        modes.append(("／神恩",dice(1,4),False))
        if lv>=9:
            repeat=budget(cls,lv,True);extra=budget(cls,lv,False)
            for rank in sorted({bank[0] for bank in (repeat,extra) if bank and bank[0]>=3}):
                modes.append((f"／{rank}环魂灵环绕",dice((rank-1)//2,8),not repeat or repeat[0]<rank))
    if cls=="Warlock" and lv>=5:
        bank=budget(cls,lv,True)
        if bank and bank[0]>=3:modes.append((f"／{bank[0]}环魂灵环绕",dice((bank[0]-1)//2,8),False))
    if cls=="Bard" and name=="College of Valor" and lv>=10:
        bank=budget(cls,lv,False)
        if bank and bank[0]>=4:modes.append((f"／预开{bank[0]}环咒唤微元素群",dice(bank[0]-2,8),True))
    extra_reach=10 if name=="Path of the World Tree" and lv>=10 or name=="Path of the Giant" and lv>=14 else 5 if name=="Path of the Giant" or name=="Rune Knight" and lv>=18 else 0
    result=[]
    for weapon,(face,base_reach,tag) in WEAPONS.items():
        if pact and tag!="cleave_pole":continue
        reach=base_reach+extra_reach
        if not near and reach<20 and name!="Echo Knight":continue
        delivery=min(15,reach) if near else 30 if name=="Echo Knight" else reach
        geom=range_flag(reach) if near else "cleave_pair20far"
        for label,ongoing,spent in modes:
            if not near and "魂灵环绕" in label:continue
            for surge in ((False,True) if chassis=="Fighter" and lv>=2 else (False,)):
                pool=dice(1,face,3 if gstyle else 1)+radiant+ongoing
                incident=attack(pool,strength+magic+rage+(pb if gwm else 0),pb+strength+magic,edge=edge,
                                gwmBonus=pb if gwm else 0,studied=chassis=="Fighter" and lv>=13)
                second=deepcopy(incident)
                if name=="Fey Wanderer":second["dice"]+=dice(1,6 if lv>=11 else 4)
                cost=Access(spend=int(spent or surge and lv<17),build=int(feat_path),gear=magic,special=int("预开" in label))
                suffix=label+("／动作如潮重试" if surge else "")
                title=("巨斧" if weapon=="Greataxe" else "戟")+"横扫"+suffix
                route=cleave_route(title,incident,strength,n*(1+int(surge)),delivery,weapon=weapon,secondary=second,
                    access=cost,tags=(tag,geom),ledger="只让一次真实命中解锁对第二人的独立攻击。首击归原武器动作，第二击保留合法逐击附伤。两个目标须相距五尺且均在实际触及范围。")
                if "魂灵环绕" in label or "预开" in label:route.conc=True
                result.append(route)
                if pact and near and not label and lv>=pact_card["gate"]:
                    changed=deepcopy(route.turns)
                    if general=="shadow_pact":
                        for e in changed[0]:e.update(edge=True,withinFive=True)
                        strict="+".join(sorted((tag,range_flag(5))))
                    else:
                        # Spend the bonus and concentration on the designated
                        # second creature. The primary attack gets no Hex die.
                        changed[0][1]["dice"]+=dice(1,6);strict=route.deploy
                    if general=="fey_pact" and cls=="Paladin":
                        result.append(route.variant(name="脆弱诅咒次目标／"+title,turns=changed,conc=True))
                    else:
                        for once in (False,True):
                            turns=changed if once else drop_pacts.paired(changed,route.turns)
                            result.append(route.variant(name=("暗影诱捕者" if general=="shadow_pact" else "脆弱诅咒次目标")+
                                ("／关键场／" if once else "／两战／")+title,turns=turns,conditions=strict,deploy=strict,
                                conc=general=="fey_pact",access=replace(cost,spend=max(cost.spend,int(once)))))
                    if general=="fey_pact":
                        m=pact_card["cha"] if cls=="Paladin" else max(0,pact_card["wis"])
                        pulse=save([],8+pb+m,"wis",half=False,targets=2,pactWarpStart=True)
                        active=[[pulse,*route.turns[0]]]
                        for once in (False,True):
                            result.append(route.variant(name="妖精时流扭曲／"+("关键场／" if once else "两战／")+title,
                                turns=active if once else drop_pacts.paired(active,route.turns),
                                access=replace(cost,spend=max(cost.spend,int(once)))))
                if name=="Battle Master":
                    mastery=12 if lv>=18 else 10 if lv>=10 else 8
                    tr=deepcopy(route.turns);tr[0][0]["link"]={"kind":"splash","dice":dice(1,mastery)}
                    result.append(route.variant(name="横扫攻击战技／"+title,turns=tr,
                        ledger=route.ledger+" 另花一枚卓越骰发动横扫攻击；额外精通攻击仍要单独命中。"))
                if name=="Hunter":
                    tr=deepcopy(route.turns);h=deepcopy(incident)
                    h.update(target=1,weapon="main",weaponType=weapon.lower(),weaponObject="main")
                    tr[0].insert(1,h)
                    result.append(require(route.variant(name="破敌如潮／"+title,turns=tr,
                        ledger=route.ledger+" 另取已备的破敌如潮；第二目标先受该次攻击，然后才能再作为横扫的目标。猎人印记不同时附在两人身上。"),"hunter_horde"))
                if name=="Sorrow Knight" and lv>=7 and near:
                    face_s=12 if lv>=15 else 10 if lv>=10 else 8
                    tr=deepcopy(route.turns);tr[0][0].update(onceBonus={"key":"绝望打击","dice":dice(1,face_s),"charges":1},markSpellTurn=True)
                    tr[0].append(save(dice(1,face_s),8+pb+(2 if lv<14 else 3),"wis",spell=True,targets=2))
                    result.append(route.variant(name="可怖面相／"+title,turns=tr,access=replace(cost,spend=1),
                        ledger=route.ledger+" 回气占附赠，已用绝望打击施加惧意的目标单独以劣势豁免。"))
    return result

