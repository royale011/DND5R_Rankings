"""Explicit greatsword, polearm and light-weapon schedules added to the six DPR lanes."""
from dataclasses import replace
from ..model import Access,Route,attack,dice,primary,proficiency


def _actions(cls,level,sustained,one_fight):
    available=cls=="Fighter" and level>=2 and (not sustained or level>=17 or one_fight)
    return (False,True) if available else (False,)


def _heavy(cls,level,lane,one_fight,sheet=None):
    if not lane.startswith("close"):return []
    barbarian=cls=="Barbarian";fighter=cls=="Fighter";paladin=cls=="Paladin";ranger=cls=="Ranger"
    mod=(3+int(level>=4)+int(level>=6)) if fighter else 7 if barbarian and level==20 else primary(level)
    if sheet:mod=sheet["ability_mod"]
    gwm=("GWM" in sheet["feats"]) if sheet else level>=4
    pb=proficiency(level);rage=2+int(level>=9)+int(level>=16) if barbarian else 0
    n=1+int(level>=5)+int(fighter and level>=11)+int(fighter and level==20)
    rounds=3 if lane.endswith("sustained") else 1
    out=[]
    for greatsword in (True,False):
        # GWM 4, STR ASI at 8; a greatsword needs no Polearm Master.
        # Native styles: Fighter 1 and half casters 2. Barbarians buy the
        # TCE Fighting Initiate after STR20, at 12 (greatsword) or 16 (PAM at 12).
        style= fighter or (level>=2 and (paladin or ranger)) or (barbarian and level>=(12 if greatsword else 16))
        styles=(False,True) if style and not fighter else (style,)
        if sheet:styles=("GWF" in sheet["styles"],)
        for gwf in styles:
            floor=3 if gwf else 1
            for mark in ((False,True) if ranger else (False,)):
                reach=5 if greatsword else 10
                magic=dice(1,8) if paladin and level>=11 else []
                if mark:magic+=dice(1,10 if level==20 else 6)
                handed=dice(2,6,floor) if greatsword else dice(1,10,floor)
                main=attack(handed+magic,mod+rage+(pb if gwm else 0),pb+mod,weapon="main",
                            edge=(barbarian and level>=2 or mark and level>=17),graze=mod,studied=fighter and level>=13,
                            gwmBonus=pb if gwm else 0,weaponAbilityMod=mod,usesAbilityDamage=True)
                hew=dict(main,flat=mod+rage,whenCrit=True,actionEconomy="bonus",gwmBonus=0)
                pommel=dict(main,dice=dice(1,4,floor)+magic,flat=mod+rage,actionEconomy="bonus",gwmBonus=0)
                pam=not greatsword and (("PAM" in sheet["feats"]) if sheet else level>=(8 if fighter else 12))
                if pam and gwm:pommel=dict(pommel,hewDice=handed+magic)
                for surge in _actions(cls,level,rounds==3,one_fight):
                    for brutal in ((False,True) if barbarian and level>=9 else (False,)):
                        turns=[]
                        for i in range(rounds):
                            tr=[main]*(n*(2 if surge and i==0 else 1))
                            if brutal:
                                tr[-1]=dict(tr[-1],noAdv=True,dice=tr[-1]["dice"]+dice(1+int(level>=17),10))
                            if i or not (barbarian or mark):
                                if pam:tr.append(pommel)
                                elif gwm:tr.append(hew)
                            turns.append(tr)
                        name=("巨剑" if greatsword else "双手长柄")+("·巨武器战斗" if gwf else "·普通骰")
                        if mark:name+="·猎人印记"
                        if brutal:name+="·凶蛮打击"
                        if surge:name+="·动作如潮"
                        ledger=("普通巨剑，5尺，2d6" if greatsword else "普通长柄，10尺，1d10")
                        ledger+="。熟练加值只给已选GWM的攻击动作命中；附赠劈斩或柄击择一。"
                        if gwf:ledger+=(" 传奇兼容战斗入门占一项ASI，" if barbarian else " 本职巨武器战斗风格，")+"只把武器本骰1、2视作3。"
                        if mark:ledger+=" 首轮附赠标记，等级17起获得普通优势；力量重武器不获精灵之准。"
                        if barbarian:ledger+=" 首轮附赠狂暴，后续空闲附赠才可补击。"
                        out.append(Route(name,turns,Access(spend=int(surge)),reach,ledger,"长柄/重武器",conc=mark))
    return out


def _light_schedules(cls,lv):
    """(label, ability modifier, style, Dual Wielder, Elven Accuracy)."""
    mod=(3+int(lv>=4)+int(lv>=6)) if cls=="Fighter" else 7 if cls=="Barbarian" and lv==20 else primary(lv)
    if cls!="Barbarian":
        hasstyle=cls=="Fighter" or lv>=2
        options=[("迅击／无双持客",mod,False,False,False)]
        if hasstyle:options.append(("双武器战斗／迅击",mod,True,False,False))
        if lv>=4:
            options.append(("双持客／无风格",mod,False,True,False))
            if hasstyle:options.append(("双武器战斗＋双持客",mod,True,True,False))
        if lv>=(8 if cls=="Fighter" else 12) and hasstyle:
            options.append(("精灵敏捷双持",mod,True,True,True))
        return options
    cap=2 if lv==20 else 0
    options=[("力量双轻／无风格",mod,False,False,False)]
    if lv>=4:
        options.append(("4级双持客／8级ASI",mod,False,True,False))
        # Fighting Initiate grants a style but no ability point. At 4-7,
        # taking it leaves starting Strength 17, not the usual 18/19.
        strict=3+int(lv>=8)+int(lv>=12)+cap
        options.append(("4级战斗入门／8双持客／12ASI",strict,True,lv>=8,False))
    if lv>=8:
        strict=4+int(lv>=12)+cap
        options.append(("4双持客／8战斗入门／12ASI",strict,True,True,False))
    if lv>=12:options.append(("4双持客／8ASI／12战斗入门",mod,True,True,False))
    return options


def _light(cls,level,lane,one_fight,sheet=None):
    close=lane.startswith("close");sustained=lane.endswith("sustained")
    n=1+int(level>=5)+int(cls=="Fighter" and level>=11)+int(cls=="Fighter" and level==20)
    rounds=3 if sustained else 1
    pb=proficiency(level)
    rage=2+int(level>=9)+int(level>=16) if cls=="Barbarian" else 0
    buffs=("原武器","猎人印记") if cls=="Ranger" else ("原武器","神恩") if cls=="Paladin" else ("原武器",)
    if sheet:buffs=("原武器",)
    out=[]
    # Multiple advancement orders converge; no need to pay for identical
    # hand/ability schedules just because their earlier feat order differed.
    builds={}
    schedules=_light_schedules(cls,level) if sheet is None else [
        ("固定进度双轻",sheet["ability_mod"],"TWF" in sheet["styles"],"DW" in sheet["feats"],False)]
    for label,mod,style,dual,elf in schedules:
        builds.setdefault((mod,style,dual,elf),label)
    for (mod,style,dual,elf),label in builds.items():
        # At reach 20, handaxes are STR weapons. A finesse-only triple-d20
        # alternative can throw two distinct daggers (no Vex on either).
        finesse_throw=not close and elf
        vex=not finesse_throw
        for buff in buffs:
            rider=dice(1,8) if cls=="Paladin" and level>=11 else []
            if buff=="猎人印记":rider+=dice(1,10 if level==20 else 6)
            if buff=="神恩":rider+=dice(1,4)
            adv=(bool(rage) and level>=2) or (buff=="猎人印记" and level>=17)
            general=dict(edge=adv,studied=cls=="Fighter" and level>=13,elf=elf,weaponAbilityMod=mod)
            main=attack(dice(1,4 if finesse_throw else 6)+rider,mod+rage,pb+mod,
                        weapon="main",mastery="vex" if vex else "",**general)
            nick=attack(dice(1,6 if close else 4)+rider,(mod if style else 0)+rage,
                        pb+mod,weapon="off",lightAttack="nick",usesAbilityDamage=style,**general)
            ba=dict(main,weapon="off",flat=(mod if style else 0)+rage,actionEconomy="bonus",lightAttack="dual",usesAbilityDamage=style)
            if close and dual and level>=5:
                # First light weapon, distinct Nick blade and rapier can be
                # drawn/stowed across the two ordinary Attack-action attacks
                # (+the once-per-turn Nick attack). This is only a melee route.
                ba=dict(ba,dice=dice(1,8)+rider)
            for surge in _actions(cls,level,sustained,one_fight):
                for brutal in ((False,True) if cls=="Barbarian" and level>=9 else (False,)):
                    turns=[]
                    for i in range(rounds):
                        tr=[main]*(n*(2 if surge and i==0 else 1))+[nick]
                        if dual and (i or not rage and buff=="原武器"):tr.append(ba)
                        if brutal:
                            tr[-1]=dict(tr[-1],dice=tr[-1]["dice"]+dice(1+int(level>=17),10),noAdv=True)
                        turns.append(tr)
                    name=label+"·"+("近战" if close else "双匕投掷" if finesse_throw else "投斧")
                    if buff!="原武器":name+="·"+buff
                    if surge:name+="·动作如潮"
                    if brutal:name+="·凶蛮打击"
                    ledger="同一固定进度，先攻持普通轻武器。Vex主手与Nick副手分开；动作如潮只增加正常主击，每回合一次Nick、至多一次双持客附赠。"
                    if finesse_throw:ledger+=" 两把匕首都用敏捷，主刀无Vex。"
                    if cls=="Barbarian":ledger+=" 战斗入门没有属性+1。首轮狂暴占附赠；狂暴伤害加在每次合格力量命中。"
                    if not style:ledger+=" 没有双武器战斗风格，额外轻型／双持客攻击不加正的力量或敏捷。"
                    record=Route(name,turns,Access(spend=int(surge)),5 if close else 20,ledger,"双持",conc=buff=="猎人印记")
                    out.append(record)
                    if close and any(e.get("lightAttack")=="dual" for tr in turns for e in tr):
                        if level>=5:
                            # Keep B in the second hand instead of stowing it
                            # to draw a distinct rapier C. Its ordinary die is
                            # d6 and its mastery is Nick, not Vex.
                            same_b=[]
                            for tr in turns:
                                part=[]
                                for e in tr:
                                    if e.get("lightAttack")=="dual":
                                        e=dict(e,dice=[nick["dice"][0],*e["dice"][1:]],mastery="",weaponObject="nick")
                                    part.append(e)
                                same_b.append(part)
                            out.append(record.variant(name=name+"·附赠仍用弯刀",turns=same_b,
                                       ledger=ledger+" Nick与附赠均由同一把弯刀B实际挥出，不换刺剑。"))
                        # The distinct Nick weapon B made a Light attack as
                        # part of the Attack action. It can qualify Dual
                        # Wielder's BA with primary A. This matters when only
                        # A is enchanted or infused by Elemental Cleaver.
                        def main_bonus(e):
                            if e.get("lightAttack")!="dual":return e
                            pool=list(e["dice"]);pool[0]=main["dice"][0]
                            return dict(e,dice=pool,weapon="main",mastery=main.get("mastery",""),weaponObject="main")
                        return_main=[[main_bonus(e) for e in tr] for tr in turns]
                        out.append(record.variant(name=name+"·附赠回主手",turns=return_main,
                            ledger=ledger+" 另一把轻武器B在攻击动作内作Nick，满足双持客的触发；附赠用不同的主手A，仍只占一个附赠。"))
    return out


def style_routes(cls,level,lane,one_fight=False):
    if cls not in ("Barbarian","Fighter","Ranger","Paladin") or lane.endswith("aoe"):return []
    variants=_heavy(cls,level,lane,one_fight)+_light(cls,level,lane,one_fight)
    if cls=="Paladin":
        from .martial_sheets import _shield,paladin_style_sheet
        variants+=_shield(level,lane,paladin_style_sheet(level,"shield"))
    return variants

def throw_endpoints(routes,level):
    """Pair the same carried loadout at 20/30 and 60 feet; no statistical refit."""
    out=[]
    for r in routes:
        if r.loadout not in ("双持","投掷","单手盾") or not 15<r.reach<60 or "［近投］" in r.name or "［长投］" in r.name:
            out.append(r)
            continue
        near=r.variant(name=r.name+"［近投］")
        def thrown(e):
            if e.get("kind")!="attack" or not e.get("weapon"):return e
            changed=dict(e,longThrowDisadv=True)
            if changed.pop("noAdv",False):
                # At long range Reckless and disadvantage cancel. There is no
                # advantage to give up for this optional Brutal Strike.
                pool=list(changed["dice"])
                if not pool or pool[-1][:2]!=[1+int(level>=17),10]:
                    raise ValueError(("无法识别长投时的凶蛮骰",r.name,pool))
                changed["dice"]=pool[:-1]
            return changed
        far=r.variant(name=r.name+"［长投］",reach=60,turns=[[thrown(e) for e in tr] for tr in r.turns],
                      ledger=r.ledger+" 同备武器60尺改长投劣势；与任何优势抵消，不能以此换凶蛮骰。")
        out.extend((near,far))
    return out


def knight_style_routes(level,lane):
    """War Magic replaces one *ordinary* attack per Attack action, including Surge."""
    if level<7 or lane.endswith("aoe"):return []
    from ..martial import weapon_routes,style_family
    from ..model import budget,cantrip
    near=lane.startswith("close")
    n=1+sum(level>=x for x in (5,11,20))
    step=cantrip(level);mental=3+int(level>=12)+int(level>=16)
    out=[]
    for r in weapon_routes("Fighter",level,lane):
        family=style_family(r)
        if family not in ("dual","greatsword","polearm"):continue
        if not near and family!="dual":continue
        # The incoming fighter sheet buys the weapon feat at 4 and its main
        # ASI at 6 or 8. INT 16 + ASIs at 12/16; an optional extra feat such
        # as Elven Accuracy can select its mental increase at 8/14.
        turns=[]
        for tr in r.turns:
            part=list(tr)
            pos=[j for j,e in enumerate(part) if e.get("weapon")=="main" and e.get("actionEconomy")!="bonus" and not e.get("lightAttack")]
            if not pos or len(pos)%n:break
            for j in pos[n-1::n]:
                e=part[j];main_mod=e["bonus"]-proficiency(level)
                extra=dice(step-1,8 if near else 6)
                # A cantrip's internal attack doesn't claim the Attack-action
                # GWM bonus. At level 7+, an unreplaced normal light hit remains
                # in each Attack action to unlock Nick/Dual Wielder.
                flat=e["flat"]-e.get("gwmBonus",proficiency(level) if family in ("greatsword","polearm") else 0)
                if not near:flat+=mental-main_mod
                part[j]=dict(e,dice=e["dice"]+extra,flat=flat,bonus=e["bonus"] if near else proficiency(level)+mental,
                             gwmBonus=0,cantrip=True,attackAbility=e.get("attackAbility","str") if near else "int",
                             weaponAbilityMod=e.get("weaponAbilityMod",main_mod) if near else mental,
                             castSpell="Booming Blade" if near else "True Strike")
            turns.append(part)
        if len(turns)!=len(r.turns):continue
        war=r.variant(name="战争魔法·"+("轰雷剑" if near else "克敌先击")+"／"+r.name,turns=turns,
                      reach=min(r.reach,5) if near else r.reach,
                      ledger=r.ledger+" 每个合法攻击动作换一次普通攻击为武器戏法，Nick始终每回合一次。")
        out.append(war)
        if near and level>=13:
            from .martial_common import without_ba
            affordable=any(rank>=3 for rank in budget("EldritchKnight",level,True))
            for seed in (r,war):
                for warned in (False,True):
                    boosted=[]
                    for i,turn in enumerate(seed.turns):
                        paid=without_ba(list(turn),i,seed,level,"Fighter") if i==0 and not warned else turn
                        boosted.append([dict(e,dice=e["dice"]+dice(1,8)) if e.get("weapon") else e for e in paid])
                    if not affordable and lane.endswith("sustained"):continue
                    req=replace(seed.access,spend=max(seed.access.spend,int(not affordable)),special=int(warned))
                    out.append(seed.variant(name=seed.name+"·三环魂灵环绕"+("（预警）" if warned else "（冷启）"),turns=boosted,
                        access=req,conc=True,reach=min(10,seed.reach),
                        ledger=seed.ledger+" 本人三环位、专注、10尺；三/四环每次命中都是1d8，只有五环才升2d8。"
                               +(" 先前真实回合已支付附赠，入战可用自己的附赠。" if warned else " 首轮附赠施法，只保留攻击动作、Nick及已经支付的如潮。")))
    return out
