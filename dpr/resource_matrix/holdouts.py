"""Out-of-sample subclasses/builds. Their levels never enter the 13-class calibration."""
from .model import (Access,Route,attack,budget,cantrip,dice,primary,proficiency,
                    repeated,save,slots,turret_levels)


def knight(lv,lane):
    if lv<3:return []
    close=lane.startswith("close"); sus=lane.endswith("sustained"); aoe=lane.endswith("aoe")
    pb=proficiency(lv);phys=primary(lv);intel=3+(lv>=12)+(lv>=16)
    n=1+sum(lv>=v for v in (5,11,20));step=cantrip(lv);dc=8+pb+intel
    # Separate coherent melee/ranged profiles. The archer spends its ability
    # increases on DEX, INT and the two prerequisites before adopting the heavy crossbow.
    if close:
        w=attack(dice(1,10,3),phys+(pb if lv>=4 else 0),pb+phys,weapon="main",graze=phys,studied=lv>=13)
    else:
        dex=3+(lv>=6)+(lv>=8)
        w=attack(dice(1,10 if lv>=16 else 8),dex+(pb if lv>=4 else 0),pb+dex+2,weapon="main",studied=lv>=13)
    reach=10 if close else 100
    out=[]
    def add(name,seq,range_,require=Access(),ledger="",kit="奥法武器",conc=False):
        out.append(Route(name,seq if sus else seq[:1],require,range_,ledger,kit,conc=conc))
    if aoe:
        for s in (0,1):
            pool=budget("EldritchKnight",lv,not s)
            if not pool:continue
            top=pool[0]
            if close:
                choices=[("剑刃爆发",0,step,6,"dex",5,False),("燃烧之手",1,3,6,"dex",15,True),
                         ("雷鸣波",1,2,8,"con",15,True)]
            else:
                choices=[("酸液飞溅",0,step,6,"dex",60,False),("粉碎音波",2,3,8,"con",60,True),
                         ("束缚冰霜",2,3,8,"con",30,True),("火球术",3,8,6,"dex",150,True),
                         ("冰风暴",4,0,6,"dex",300,True)]
            count=2 if close else 3
            for name,base,nd,ds,ability,rng,half in choices:
                if base>top:continue
                for rank in sorted({base,top} if base else {0}):
                    damage=dice(nd+rank-base,ds) if name!="冰风暴" else dice(2,10)+dice(4,6)
                    spell=save(damage,dc,ability,half=half,targets=count,spell=True)
                    add(name+f"·完整动作{rank}环",[[spell]],rng,Access(s),"使用魔法动作；本轮其余通常攻击不再发生。","奥法施法")
                    cost=(1 if base==0 and lv>=7 else 2 if 1<=base<=rank<=2 and lv>=18 else 0)
                    if not cost:continue
                    marks=[]
                    for i in range(n-cost):
                        marks.append(dict(w,markOnly=True,mark=lv>=10,target=i%count))
                    label="战争魔法·一换" if cost==1 else "精通战争魔法·两换"
                    add(label+name+f"（{rank}环）",[marks+[spell]],min(reach,rng),Access(s),
                        f"攻击动作的{n}击用{cost}击施法，其余{n-cost}击保留。先命中的不同目标各自对下一次本人的法术豁免劣势。范围分子只计法术，保留的武器伤害另算。","奥法施法")
                    if cost==2 and n>=3 and not close:
                        # Distinct replacements in the same Attack action. The
                        # selected conservative benchmark keeps this as a disclosed option.
                        can=save(dice(step,6),dc,"dex",half=False,targets=count,spell=True)
                        add("精通战争魔法·两换＋一换/"+name, [marks[:-1]+[spell,can]],min(reach,rng,60),Access(s,build=1),
                            "同一攻击动作的两个和一个不同名额分别施展环法与戏法。总共替换三击；只花一个法术位。","奥法施法")
        return out
    if lv>=7:
        can=(attack(w["dice"]+dice(step-1,8),phys,pb+phys,weapon="main",cantrip=True,studied=lv>=13) if close else
             attack(w["dice"]+dice(step-1,6),intel,pb+intel+2,weapon="main",cantrip=True,studied=lv>=13))
        one=[w]*(n-1)+[can]
        for surge in (False,True) if not sus or lv>=17 else (False,):
            pommel=[dict(w,dice=dice(1,4,3),flat=phys,actionEconomy="bonus",gwmBonus=0)] if close and lv>=14 else []
            turns=[one*(2 if surge and i==0 else 1)+pommel for i in range(3)]
            add("战争魔法·武器戏法"+("＋如潮" if surge else ""),turns,5 if close else reach,Access(int(surge)),
                "一次攻击动作用一击施放轰雷剑／克敌先击，余下照常攻。每个如潮攻击动作另有一次替换。","长柄/重武器" if close else "弩")
        if lv>=18:
            # Spellfire Flare (Wizard) has two attacks at level 2, one at level 1.
            # It can be cast at 10–15 feet only for the close CME route; ordinary
            # ranged Spellfire is classified on the ranged side.
            if not close:
                rays=attack(dice(2,10),0,pb+intel,count=2)
                for surge in (False,True):
                    t=[[w]*(n-2)+[rays]+(one if surge else [])]+[one,one]
                    add("精通战争魔法·二环咒火"+("＋如潮" if surge else ""),t,60,Access(1),
                        "牺牲两击放二环咒火；如潮可再取攻击动作，但本回合已经用过带位法术。","弩")
        if lv>=19 and close:
            for warned in (False,True):
                cme=dice(2,8)
                post=[dict(e,dice=e["dice"]+cme) for e in one]
                # One level 4 slot per day, so even the cold route is a daily stress case.
                opening=post if not warned else post*2
                turns=[opening,post,post]
                add("奥法四环微元素＋战争魔法"+("（预警）" if warned else "（冷启）"),turns,5,
                    Access(1,special=int(warned or sus)), "唯一四环位，冷启动首轮魔法动作施法、动作如潮后取攻击动作。预警时动作如潮留到首轮。","长柄/重武器",True)
    if lv>=7:
        from .subclasses.martial_objects import identify_weapon_objects
        from .subclasses.martial_loadouts import knight_style_routes
        out=identify_weapon_objects("Fighter",lv,lane,out)
        out.extend(knight_style_routes(lv,lane))
    return out


def turret(lv,lane,one_fight=False):
    f,w,b=turret_levels(lv)
    close=lane.startswith("close");sus=lane.endswith("sustained");aoe=lane.endswith("aoe")
    step=cantrip(lv);pb=proficiency(lv);cha=3+(b>=4)+(b>=8);dex=3+(b>=12)+(b>=16)
    out=[]
    def put(name,seq,reach,req=Access(),ledger="",kit="勇气契刃",conc=False):
        out.append(Route(name,seq if sus else seq[:1],req,reach,ledger,kit,boon=False,conc=conc))
    if aoe:
        if b>=6:
            cnt=2 if close else 3
            # Any known cantrip, including the selected origin cantrip or a Warlock
            # cantrip, now takes ONE attack. This is a class-created action saving.
            a=attack(dice(1,6 if close else 8),cha if close and w else dex,pb+(cha if close and w else dex),
                     weapon="main",markOnly=True)
            sp=save(dice(step,6),8+pb+cha,"con" if close else "dex",half=False,targets=cnt)
            put("勇气额外攻击·一换"+("雷鸣破" if close else "酸液飞溅"),[[a,sp]],5 if close else 60,
                Access(build=0 if close else 1),"同一攻击动作保留一击。远程分支以法术学徒取得酸液，勇气6赋予替换动作的增量。","勇气替换")
        return out
    attr=cha if w and close else dex
    weapon=attack(dice(1,6 if close else 8),attr,pb+attr,weapon="main",mastery="" if close else "vex")
    off=attack(dice(1,6),dex,pb+dex,weapon="off")
    eb=lambda rider:attack(dice(1,10)+rider,cha if w>=2 else 0,pb+cha,count=step,cantrip=True)
    simple=([weapon,off] if close else [weapon])
    melee_reach=5 if close else 80
    for marked in (False,True) if w and (not sus or len(slots("ValorTurret",lv))>=2) else (False,):
        rider=dice(1,6) if marked else []
        main=dict(weapon,dice=weapon["dice"]+rider);nick=dict(off,dice=off["dice"]+rider)
        if b>=6:
            action=[main,eb(rider)]+([nick] if close else [])
        elif not close and w:action=[eb(rider)]
        else:action=[main,nick] if close else [main]
        turns=[action+([main] if b>=14 and (not marked or i) else []) for i in range(3)]
        put("契刃／魔能爆"+("·脆弱诅咒" if marked else ""),turns,melee_reach,Access(spend=int(marked and lv==2)),
            "一把魅力契刃，另一把用敏捷。勇气6以整道魔能爆换一击；Nick每回合一次。勇气14战斗魔法和施诅咒共用附赠。","勇气契刃",marked)
    if close and b>=10:
        for gear in (0,2):
            for peak in (False,True):
                # The two-encounter baseline uses the lower member of every
                # slot pair. A daily opening may use all the top slots once.
                for warned in (False,True):
                    pool=budget("ValorTurret",lv,(sus and not gear and not one_fight) or not peak)
                    if not pool:continue
                    r=8 if gear else pool[0]
                    if r<4:continue
                    later=list(pool if gear else pool[1:])
                    x=dice(r-2,8)
                    main=dict(weapon,dice=weapon["dice"]+x,bonus=weapon["bonus"]+3*bool(gear),
                              flat=weapon["flat"]+3*bool(gear),nat=30 if gear else 0,vorpal=bool(gear))
                    nick=dict(off,dice=off["dice"]+x)
                    beam=eb(x)
                    if gear:beam=dict(beam,bonus=pb+cha)  # no spare spell focus in this kit
                    action=[main,beam,nick]
                    turns=[]; remaining=list(later)
                    for i in range(3):
                        start=not warned and i==0
                        if start:
                            row=[main] if b>=14 else []
                            if peak and f>=2 and not sus:row+=action
                        else:
                            surge=peak and f>=2 and (i==(0 if warned else 1)) and (not sus or gear or one_fight)
                            rank=remaining.pop(0) if peak and remaining else 0
                            # Compare the named ray build, plus 2026 Spellfire as a separately prepared choice below.
                            if rank>=2:
                                row=[attack(dice(2,6)+x,0,pb+cha,count=rank+1)]
                                if surge:row+=action
                            else:
                                row=action+([main,beam] if surge else [])
                            if b>=14:row.append(main)
                            # Illusionist's Bracers compete with both Battle Magic
                            # and Nick timing. Repeat EB only if actually cast.
                            if gear and beam in row:
                                if b>=14:row.pop()
                                row.append(beam)
                        turns.append(row)
                    kit="八环插件／斩首弯刀／幻影师护臂" if gear else "职业位"
                    put("CME炮台·"+kit+("＋倾泻" if peak else "＋常续")+("（预警）" if warned else "（冷启）"),
                        turns,5,Access(int(peak),gear=gear,special=int(warned)),
                        f"按固定升级顺序。CME {r}环，后续余位 {later}；仅自用一份专注。战士2如潮限攻击动作，每短休一次；范围要求及5尺法术射手生效。",kit,True)
                    if gear and peak:
                        # Same prepared class level, newly learned second damage spell.
                        flare=[]
                        for row in turns:
                            seq=[]
                            for e in row:
                                if e.get("kind")=="attack" and e["dice"]==dice(2,6)+x and "count" in e:
                                    seq.append(dict(e,dice=dice(2,10)+x,count=e["count"]-1))
                                else:seq.append(e)
                            flare.append(seq)
                        if flare!=turns and b>=11:
                            put("CME炮台·另备咒火闪焰"+("（预警）" if warned else "（冷启）"),flare,5,
                                Access(1,gear=2,special=int(warned)),"与灼热射线分别测；额外占用一道魔法奥秘准备选择。",kit,True)
                    if peak and warned:
                        # A natural CME slot frees an attunement. Bracers (arms),
                        # a +3 +3d6 Dragon's Wrath scimitar and a +3 Wand of the
                        # War Mage each have separate slots. The wand hand must
                        # be freed to draw the Nick blade; keep the offhand free
                        # instead and forgo Nick on this focus route.
                        for use_focus in (False,True):
                            if use_focus and gear:continue
                            extra=[]
                            for tr in turns:
                                row=[]
                                for e in tr:
                                    if e.get("weapon")=="off" and use_focus:continue
                                    if e.get("weapon")=="main":
                                        base=e["dice"][0]
                                        row.append(dict(e,dice=e["dice"]+dice(3,6)+dice(2*base[0],base[1]),
                                                        flat=e["flat"]+(0 if gear else 3),bonus=e["bonus"]+(0 if gear else 3),
                                                        nat=5,vorpal=False))
                                    elif e.get("weapon")=="off":
                                        row.append(dict(e,dice=e["dice"]+dice(2,6)))
                                    else:row.append(dict(e,bonus=e["bonus"]+(3 if use_focus else 0)) if e["kind"]=="attack" else e)
                                if not gear and use_focus and any(e.get("cantrip") for e in row):
                                    # Trade Battle Magic's final weapon attack for a second EB.
                                    if b>=14 and row[-1].get("weapon")=="main":row.pop()
                                    row.append(next(e for e in row if e.get("cantrip")))
                                extra.append(row)
                            load=("职业位／战法师魔杖／龙怒／护臂" if use_focus else "插件／龙怒／护臂" if gear else "职业位／龙怒／巨化")
                            put("CME炮台·"+load+"＋巨化药水",extra,5,Access(1,gear=2,special=1),
                                "24小时药水只扩大武器本骰；魅力契刃用魅力，副手按本构筑敏捷。魔杖路线全程腾出一手持杖、放弃Nick。",load,True)
    return out
