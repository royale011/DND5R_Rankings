"""Legal weapon, unarmed and pact progressions. One loadout per benchmark."""
from .model import Access, Route, attack, budget, cantrip, dice, primary, proficiency, repeated, save

from .subclasses.martial_sheets import paladin_fixed_weapons, paladin_style_sheet, style_commitments


def weapon_routes(cls, lv, lane, one_fight=False):
    near = lane.startswith("close")
    sustained = lane.endswith("sustained")
    if lane.endswith("aoe"):
        return []
    pb, mod = proficiency(lv), primary(lv)
    step = cantrip(lv)
    rounds = 3 if sustained else 1
    routes = []

    def put(name, turns, reach, ledger, kit, *, spend=0, **kw):
        routes.append(Route(name, turns[:rounds], Access(spend=spend), reach, ledger, kit, **kw))

    def w(sides, ability=mod, *, flat=None, magic=0, aim=0, rider=(), hand="main", **kw):
        return attack(dice(1,sides)+list(rider), (ability if flat is None else flat)+magic,
                      pb+ability+magic+aim, weapon=hand, **kw)

    def count():
        if cls=="Fighter":
            return 1+sum(lv>=n for n in (5,11,20))
        if cls=="Warlock":
            return 1+sum(lv>=n for n in (5,12))
        return 1+int(lv>=5 and cls in ("Barbarian","Monk","Paladin","Ranger"))

    n=count()
    if cls in ("Barbarian","Fighter","Paladin","Ranger","Warlock"):
        # Close STR polearm. Charisma pact prioritizes STR 13, GWM and CHA ASI.
        barbarian=cls=="Barbarian"
        pact=cls=="Warlock"
        ability=(7 if barbarian and lv==20 else mod)
        if pact:
            ability=3+int(lv>=8)+int(lv>=12)
        rage=(2+(lv>=9)+(lv>=16)) if barbarian else 0
        archery=2 if cls=="Fighter" or (lv>=2 and cls=="Ranger") else 0
        if near:
            gwm=lv>=4
            pam=lv>=(8 if cls=="Fighter" else 12) if not pact else lv>=16
            imp=int(pact and lv>=3)
            attack_die=10
            gwf=3 if cls=="Fighter" else 1
            innate=dice(1,8) if cls=="Paladin" and lv>=11 else []
            core=attack(dice(1,attack_die,gwf)+innate,ability+rage+imp+(pb if gwm else 0),
                        pb+ability+imp,weapon="main",edge=barbarian and lv>=2,
                        graze=ability if cls in ("Fighter","Barbarian","Ranger","Paladin") else 0,
                        studied=cls=="Fighter" and lv>=13,gwmBonus=pb if gwm else 0)
            stick=dict(core,dice=dice(1,4,gwf)+innate,flat=ability+rage+imp,actionEconomy="bonus",gwmBonus=0)
            for surge in ((False, True) if cls=="Fighter" and lv>=2 and (not sustained or lv>=17 or one_fight) else (False,)):
                turns=[]
                for i in range(3):
                    seq=[core]*(n*(1+int(surge and i==0)))
                    if pam and (not barbarian or i):
                        seq.append(stick)
                    elif gwm and (not barbarian or i):
                        seq.append(dict(core,flat=ability+rage+imp,whenCrit=True,actionEconomy="bonus",gwmBonus=0))
                    turns.append(seq)
                put("长柄"+("·动作如潮" if surge else ""),turns,10,"攻击动作；柄击占附赠，狂暴首轮占附赠。如潮仅增加攻击动作。","长柄/重武器",spend=int(surge))
                if barbarian and lv>=9:
                    brute=[]
                    for t in turns:
                        a=list(t); ix=next((j for j in range(len(a)-1,-1,-1) if not a[j].get("whenCrit")),0)
                        a[ix]=dict(a[ix],noAdv=True,dice=a[ix]["dice"]+dice(1+int(lv>=17),10))
                        brute.append(a)
                    put("狂暴长柄·凶蛮打击",brute,10,"鲁莽给力量攻击优势；一次自愿放弃优势换伤害，首轮开狂暴。","长柄/重武器")
        else:
            # Heavy mastery adds PB to eligible Attack-action hits. Strength 13
            # is a prerequisite of the feat. Archers pay its STR-only increase.
            imp=int(pact and lv>=3)
            agi=(ability if pact else (3+int(lv>=6 if cls=="Fighter" else lv>=8)+int(lv>=8 if cls=="Fighter" else lv>=12)))
            if not barbarian:
                heavy=lv>=4
                crossbow=cls=="Fighter" and lv>=12 or cls=="Ranger" and lv>=16
                # Crossbow Expert can be delayed until after the two DEX ASIs.
                base=w(10 if crossbow else 8,agi,flat=agi+(pb if heavy else 0),
                       magic=imp,aim=archery,studied=cls=="Fighter" and lv>=13)
                if pact and lv<3:
                    base=w(8,2)  # ordinary light crossbow; no pact bow yet
                for surge in ((False,True) if cls=="Fighter" and lv>=2 and (not sustained or lv>=17 or one_fight) else (False,)):
                    put(("重弩" if crossbow else "长弓" if not pact or lv>=3 else "轻弩")+("·如潮" if surge else ""),
                        [[base]*(n*(1+int(surge and i==0))) for i in range(3)],100 if crossbow else 80 if pact and lv<3 else 150,
                        "攻击动作，箭术只给取得该风格的路线。强化契约武器在可选等级变弓。","弩" if crossbow else "弓",spend=int(surge))
                if cls=="Ranger" or pact and lv>=3:
                    mark=dice(1,10 if cls=="Ranger" and lv==20 else 6)
                    base=dict(base,dice=base["dice"]+mark,edge=cls=="Ranger" and lv>=17,
                              elf=cls=="Ranger" and lv>=16)
                    if pact and lv>=9:base=dict(base,first=dice(1,6))
                    turns=[[base]*n for _ in range(3)]
                    put("印记重弓" if not pact else "契弓脆弱诅咒",turns,90,"首轮附赠上印记／诅咒，攻击动作射击；饮命者每回合一次。","弓",conc=True)
                    if pact and lv>=5 and (not sustained or lv>=17 or one_fight):
                        smite=dict(base,first=base.get("first",[])+dice(min(5,(lv+1)//2)+1,8))
                        put("契弓诅咒·魔能斩",[[smite]*n,*turns[1:]],90,"首轮契约位施咒，再花一枚魔能斩；远程不假设击倒。","弓",spend=1,conc=True)
            if barbarian:
                jav=w(6,ability,flat=ability+rage,edge=lv>=2)
                put("狂暴标枪",repeated([jav]*n),30,"力量投掷，首轮开狂暴。","投掷")
        # Genuine light-weapon routine with one Nick attack. Bonus Action light
        # strike and Nick are the same extra attack; Dual Wielder is separate.
        if not pact:
            twf=cls=="Fighter" or cls in ("Ranger","Paladin") and lv>=2 or barbarian and lv>=12
            dual=lv>=4 and not barbarian or barbarian and lv>=8
            physical=ability
            bonus_dice=dice(1,8) if cls=="Paladin" and lv>=11 else []
            modes=["原武器"]
            if cls in ("Paladin","Ranger"):modes+=["神恩" if cls=="Paladin" else "猎人印记"]
            if cls=="Paladin" and near and lv>=9 and budget(cls,lv,True) and budget(cls,lv,True)[0]>=3:modes+=["魂灵环绕"]
            for mode in modes:
                if mode=="魂灵环绕" and len(budget(cls,lv,True))<2:continue
                turns=[]
                for i in range(3):
                    extra=list(bonus_dice)
                    if mode=="神恩" or (mode=="魂灵环绕" and i):extra+=dice(1,4)
                    if mode=="猎人印记":extra+=dice(1,10 if lv==20 else 6)
                    if mode=="魂灵环绕":extra+=dice((budget(cls,lv,True)[0]-1)//2,8)
                    adv=(barbarian and lv>=2) or (mode=="猎人印记" and lv>=17)
                    base=w(6,physical,flat=physical+rage,rider=extra,edge=adv,
                           mastery="vex",elf=cls=="Ranger" and near and lv>=16,studied=cls=="Fighter" and lv>=13)
                    nick=w(6 if near else 4,physical,flat=(physical if twf else 0)+rage,rider=extra,
                           hand="off",edge=adv,elf=cls=="Ranger" and near and lv>=16,
                           studied=cls=="Fighter" and lv>=13,lightAttack="nick",usesAbilityDamage=twf)
                    ba=dict(base,flat=(physical if twf else 0)+rage,weapon="off",actionEconomy="bonus",lightAttack="dual",usesAbilityDamage=twf)
                    # Main hand uses a handaxe at range. Nick dagger is distinct.
                    seq=[base]*n+[nick]
                    if dual and (i or mode=="原武器" and not barbarian) and (mode!="魂灵环绕" or i==2):
                        seq.append(ba)
                    turns.append(seq)
                put(mode+"·"+("双持" if near else "投斧"),turns,5 if near else 20,
                    "轻武器＋Nick；双持客附赠与开狂暴、印记、神恩、魂灵环绕互斥。","双持",conc=mode in ("猎人印记","魂灵环绕"))
                if barbarian and lv>=9:
                    b=[]
                    for t in turns:
                        b.append([*t[:-1],dict(t[-1],dice=t[-1]["dice"]+dice(1+int(lv>=17),10),noAdv=True)])
                    put("怒投／双轻·凶蛮打击",b,5 if near else 20,"一次放弃鲁莽优势。","双持")
            if cls=="Paladin" and lv>=2:
                use=budget(cls,lv,sustained and not one_fight)
                if use:
                    sr=use[0]
                    base=w(6,physical,rider=bonus_dice,mastery="vex")
                    off=dict(base,mastery="",weapon="off",lightAttack="nick")
                    ba=dict(base,weapon="off",actionEconomy="bonus",lightAttack="dual")
                    turns=[]
                    for i in range(3):
                        hit=[dict(x,first=dice(1+sr,8)) for x in [base]*n+[off]] if i==0 else [base]*n+[off]+([ba] if dual else [])
                        turns.append(hit)
                    put("双武器·至圣斩",turns,5 if near else 20,"第一次近战武器命中后用附赠至圣斩；包括投掷近战武器，不假设特攻种类。","双持",spend=1)
        elif near:
            imp=int(lv>=3)
            base=w(10,ability,flat=ability+imp+(pb if lv>=4 else 0),magic=0)
            base=dict(base,bonus=pb+ability+imp)
            if lv>=9: base=dict(base,first=dice(1,6))
            style="魂灵环绕" if lv>=5 else "脆弱诅咒"
            rider=dice(2 if lv>=9 else 1,8) if lv>=5 else dice(1,6)
            for smite in ((False,True) if lv>=5 and (not sustained or lv>=17 or one_fight) else (False,)):
                turns=[]
                for i in range(3):
                    first=base.get("first",[])+(dice(min(5,(lv+1)//2)+1,8) if smite and i==0 else [])
                    main=dict(base,dice=base["dice"]+rider,first=first)
                    seq=[main]*n
                    if lv>=16 and i: seq.append(dict(main,dice=dice(1,4)+rider,flat=ability+imp))
                    turns.append(seq)
                if not sustained or lv>=2:
                    put("契刃"+style+("·魔能斩" if smite else ""),turns,10 if lv>=5 else 5,
                        "附赠施法、攻击动作；5级渴血魔刃、12级灭世魔刃。魔能斩一次。","契刃",spend=int(smite or not budget(cls,lv,True)),conc=True)

    if cls=="Monk":
        ability=7 if lv==20 else mod
        face=(6,8,10,12)[step-1]
        monk=w(face,ability)
        # Separate ASI schedule: Weapon Master +1 DEX at 4, ASI at 8,
        # Dual Wielder at 12 and Fighting Initiate (TWF) at 16.
        nick=lv>=4
        for flurry in (False,True) if near and lv>=2 else (False,):
            for stuns in ((False,True) if lv>=5 else (False,)):
                reserve=(lv//2 if sustained and not one_fight else lv)
                turns=[]
                for i in range(3):
                    events=[monk]*n
                    if nick:events.append(dict(monk,flat=ability if lv>=16 else 0,weapon="off"))
                    if near:
                        fl=flurry and reserve>0
                        if fl:reserve-=1
                        events += [dict(monk,weapon="unarmed")]*(1+(1+int(lv>=10) if fl else 0))
                    elif lv>=12:events.append(dict(monk,flat=ability if lv>=16 else 0,weapon="off"))
                    if stuns and reserve:
                        reserve-=1
                        events=[dict(e,stun=8+pb+(5 if lv==20 else 3)) for e in events]
                    turns.append(events)
                put(("近身武艺" if near else "投匕")+("·疾风" if flurry else "")+("·震慑" if stuns else ""),
                    turns,5 if near else 20,"疾风／震慑逐轮支付功力，每两场可平分全池；成功豁免只给下一击优势。","匕首／徒手")
        if not near:
            bow=w(6,ability)
            put("短弓",repeated([bow]*n),80,"简易短弓，两次攻击；无武艺骰、无震慑。","短弓")
    if cls=="Rogue":
        # Before Steady Aim, Vex itself must earn advantage; no ally adjacent.
        sneak=dice((lv+1)//2,6)
        steady=lv>=3
        for blade in (False,True):
            if near:
                d=dice(1,8)+(dice(step-1,8) if blade else [])
                a=attack(d,mod,pb+mod,weapon="main",edge=steady,elf=lv>=4,
                         first=sneak,sneakAdv=True,mastery="vex")
            else:
                mental=2+int(lv>=10)+int(lv>=12)+int(lv>=16)
                ability=mental if blade else mod
                a=attack(dice(1,8 if blade else 6)+(dice(step-1,6) if blade else []),
                         ability,pb+ability,weapon="main",edge=steady,elf=lv>=4,first=sneak,
                         sneakAdv=True,mastery="" if blade else "vex")
            # L1-2 cannot use Steady Aim. A second finesse weapon may deliver
            # sneak only if Vex on the first gave that next attack advantage.
            seq=[a]
            if near and not blade and not steady:
                main=dict(a,dice=dice(1,6));seq=[main,dict(main,flat=0,weapon="off",mastery="")]
            put(("稳定瞄准" if steady else "伺机／Vex")+("·武器戏法" if blade else "·武器"),
                repeated(seq),5 if near else 80,"偷袭每回合一次且需优势；稳定瞄准占附赠、当回合不能先移动。戏法分支用贤者。","刺剑" if near else "轻弩／短弓")
    if cls in ("Barbarian","Fighter","Ranger","Paladin"):
        from .subclasses.martial_loadouts import style_routes,throw_endpoints
        from .subclasses.martial_objects import identify_weapon_objects
        routes=identify_weapon_objects(cls,lv,lane,[*routes,*style_routes(cls,lv,lane,one_fight)])
        if cls=="Paladin":
            from .subclasses.paladin_weapons import core_weapon_buffs
            routes.extend(core_weapon_buffs(lv,lane,routes,one_fight=one_fight))
        if not near:routes=throw_endpoints(routes,lv)
    return routes


def style_family(route):
    """Identify the actual weapon of an unmodified or subclass-derived physical rotation."""
    kit=route.loadout.split("·",1)[0]
    if kit=="双持":return "dual"
    if kit not in ("长柄/重武器","奥法武器"):return None
    if "巨剑" in route.name:return "greatsword"
    if "长柄" in route.name:return "polearm"
    if kit!="长柄/重武器":return None
    for turn in route.turns:
        for e in turn:
            if e.get("weapon")!="main" or not e.get("dice"):continue
            base=tuple(e["dice"][0][:2])
            if base==(2,6):return "greatsword"
            if base==(1,10):return "polearm"
    return None
