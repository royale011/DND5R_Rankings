"""Bard colleges and the two printed Bladesinger weapon progressions."""
from ..model import Access, Route, attack, auto, budget, cantrip, dice, primary, proficiency, save
from .full_helpers import (ability, attach, ba_free, bard_die, can_spend, count,
                           expanded, extra_value, fallback, first_event, own,
                           player_attack, rounds, weapon)


def spell_and_weapon(spec, lv, lane, base):
    """Extra Attack, cantrip substitution and the later bonus attack.

    Current and legacy bladesongs and College of Valor have different bonus
    action, handedness, and ability requirements. The pure Bard never has EB
    invocations, Action Surge, or an extra Pact Magic slot.
    """
    name=spec.name
    wizard=spec.cls=="Wizard"
    modern=name=="Bladesinger"
    legacy=name=="Bladesinging"
    close=lane.startswith("close")
    aoe=lane.endswith("aoe")
    mod,bonus,dc=ability(lv)
    pb=proficiency(lv)
    dex=3
    die=8 if close else 4 if wizard else 8
    reach=5 if close else 30 if wizard else 80
    # A single-handed sling works during Bladesong. A regular bard uses a bow.
    wstat=mod if modern else dex
    blade=attack(dice(1,die),wstat+(mod if legacy and close and lv>=14 else 0),wstat+pb,weapon="main")
    true=attack(dice(1,die)+dice(cantrip(lv)-1,6),mod+(mod if legacy and close and lv>=14 else 0),
                bonus,weapon="main",cantrip=True)
    bladecan=attack(dice(1,die)+dice(cantrip(lv)-1,8),wstat+(mod if legacy and lv>=14 else 0),
                    wstat+pb,weapon="main",cantrip=True)
    n=rounds(lane)
    out=[]
    if not aoe:
        if lv>=6:
            preferred=bladecan if close and (modern or legacy) else true
            for kind in ([true, preferred] if preferred!=true else [true]):
                rows=[]
                for i in range(n):
                    row=[kind,blade]
                    if lv>=14 and not legacy and (not wizard or i>0):
                        row.append(blade)
                    rows.append(row)
                out.append(Route("剑舞战歌·戏法额外攻击" if wizard else "勇气额外攻击·克敌先击",
                                 rows,Access(),reach,"攻击动作中一次替换为戏法；剑歌首轮附赠启动。本轮战斗魔法仅在附赠空闲时使用。","武器戏法"))
                if close:
                    # Two different Light weapons, a paid Weapon Master choice,
                    # and no Two-Weapon Fighting style. Switch d8 rapier to d6.
                    nick=attack(dice(1,6),0,pb+wstat,weapon="off")
                    lightrows=[]
                    for row in rows:
                        lights=[dict(e,dice=[[num,6,minimum] if j==0 else [num,sides,minimum]
                                              for j,(num,sides,minimum) in enumerate(e["dice"])]) for e in row]
                        lightrows.append(lights+[nick])
                    out.append(Route("轻型武器精通·Nick与额外攻击",lightrows,Access(build=1),5,
                                     "武器大师选轻型Nick武器并放弃其他通用专长；副手无正属性伤害。","双持"))
            # A real, class-slot CME. A warned branch and a cold branch use different turns.
            if close and lv>=(7 if wizard else 10):
                for spend in (0,1):
                    pool=budget(spec.cls,lv,n==3 or not spend)
                    if not pool or pool[0]<4:continue
                    r=pool[0];extra=dice(r-2,8)
                    for warned in (0,1):
                        if not warned and n==1 and (lv<14 or legacy or wizard):
                            continue
                        rows=[]
                        for i in range(n):
                            w=dict(blade,dice=blade["dice"]+extra)
                            c=dict(true,dice=true["dice"]+extra)
                            if not warned and i==0:
                                row=[w] if lv>=14 and not legacy and not wizard else []
                            else:
                                row=[c,w]
                                if lv>=14 and not legacy and (not wizard or i>0 or warned):
                                    row.append(w)
                            rows.append(row)
                        out.append(Route("本职微元素＋戏法额外攻击"+("（预警）" if warned else "（冷启）"),
                                         rows,Access(spend,special=warned),5,
                                         f"使用本人{r}环位专注，勘误后每击额外{r-2}d8。战歌与附赠攻击互斥。","武器戏法",conc=True))
                        nick=attack(dice(1,6)+extra,0,pb+wstat,weapon="off")
                        nickrows=[]
                        for i,row in enumerate(rows):
                            lights=[dict(e,dice=[[num,6,minimum] if j==0 else [num,sides,minimum]
                                                for j,(num,sides,minimum) in enumerate(e["dice"])]) for e in row]
                            if warned or i>0:lights.append(nick)
                            nickrows.append(lights)
                        out.append(Route("本职微元素＋轻武器Nick"+("（预警）" if warned else "（冷启）"),
                                         nickrows,Access(spend,build=1,special=warned),5,
                                         f"单职业{r}环、额外攻击中一次戏法。轻型副手另付武器大师取得Nick且无战斗风格；合法命中均叠勘误微元素。",
                                         "双持",conc=True))
        if lv>=14 and not legacy:
            for r in base:
                if not own(r) or r.loadout not in ("施法","武器戏法") or not any(r.turns):
                    continue
                turns=[]
                # Without activating Bladesong choose DEX. No starting BA for free.
                spare=attack(dice(1,die),dex,dex+pb,weapon="main")
                for i,row in enumerate(r.turns):
                    cast=(i==0 or any(e.get("cantrip") for e in row) or "三轮分摊" in r.name)
                    follow=spare
                    if r.name=="咒唤微元素群＋灼热射线":
                        # The setup itself is an action spell. Later volleys are
                        # also eligible, and the weapon benefits from the live CME.
                        cast=True
                        rpool=budget(spec.cls,lv,True)
                        follow=dict(spare,dice=spare["dice"]+dice(rpool[0]-2,8))
                    turns.append(list(row)+([follow] if cast and ba_free(r,i) else []))
                if turns!=r.turns:
                    out.append(can_spend(r,"战斗魔法",turns,"实际施法后支付附赠攻击，射程取两者交集。",
                                         reach=min(r.reach,reach)))
    elif lv>=6:
        # Only damage by the area source counts, as in the existing EK benchmark.
        for r in base:
            if r.name not in ("Acid Splash","Thunderclap","Sword Burst","Word of Radiance","翠炎剑·命中并跳火"):
                continue
            if r.portable_area and r.name not in ("Acid Splash","Sword Burst","翠炎剑·命中并跳火"):
                continue
            if r.portable_area and not (r.access.build or wizard):continue
            prefix="勇气额外攻击·一换酸液" if not wizard and r.name=="Acid Splash" else "额外攻击·一换"
            out.append(r.variant(name=prefix+"／"+r.name,portable_area=False,
                                 ledger=r.ledger+" 攻击动作只以一击替换为戏法，剩余纯单体攻击不记群伤。"))
    return out


def bard(spec,lv,lane,base):
    name=spec.name;close=lane.startswith("close");aoe=lane.endswith("aoe");n=rounds(lane)
    mod,bonus,dc=ability(lv);die=bard_die(lv);pb=proficiency(lv)
    uses=max(1,mod//2) if n==3 else 1
    extra=set()
    if name=="College of Lore" and 6<=lv<10:
        # Two discoveries available on any one sheet. Never combine three here.
        extra={"Fireball","Spirit Guardians","Conjure Animals","Summon Fey","Conjure Minor Elementals",
               "Conjure Woodland Beings","Scorching Ray","Spellfire Flare","Summon Celestial","Conjure Celestial"}
    out=expanded(spec,lv,lane,extra)
    choices=base+out
    if name=="College of Valor":
        return out+spell_and_weapon(spec,lv,lane,choices)
    if name=="College of Glamour":return out
    if name=="College of Creation":
        if lv>=6 and not aoe and n==3:
            slam=attack(dice(1,10),pb,bonus,pet=True)
            for r in choices:
                if not own(r) or not any(r.turns):continue
                for warned in (0,1):
                    rows=[]
                    for i in range(len(r.turns)):
                        source_turn=i if warned else i-1
                        row=list(r.turns[source_turn]) if source_turn>=0 else []
                        if source_turn<0 or ba_free(r,source_turn):row.append(slam)
                        rows.append(row)
                    out.append(can_spend(r,"创生舞物"+("（预先活化）" if warned else ""),rows,
                                "一小时舞物使用施法攻击加值，近战触及5尺。首轮动作活化，附赠下令。预先活化另记预警。",
                                special=warned))
        # An actual ally receiving inspiration must spend the die on its attack.
        if aoe:
            mote=save(dice(1,die),dc,"con",half=False,targets=count(lane))
            out.append(Route("创造音符·队友花用攻击激励",[[mote]],Access(allies=1),
                             5 if close else 60,"队友攻击检定实际消耗激励；所投激励骰造成雷鸣，独立体质豁免。","学院能力",occupied=0))
    elif name=="College of Dance" and close and not aoe:
        punch=attack(dice(1,die),3,3+pb,weapon="unarmed")
        out+=attach(choices,"舞步·徒手",punch,"向队友使用激励的同一附赠附带一击；本人敏捷16。",limit=uses,bonus=True)
    elif name=="College of Eloquence":
        for r in choices:
            if not own(r):continue
            turns=[];left=uses
            for i,row in enumerate(r.turns):
                new=first_event(row,lambda e:e["kind"]=="save",lambda e:dict(e,savePenaltyDie=die))
                if new!=row and left and ba_free(r,i):
                    left-=1;turns.append(new)
                else:turns.append(row)
            if turns!=r.turns:out.append(can_spend(r,"动摇心弦",turns,"附赠激励，只削弱一名敌人的下一次豁免。",reach=min(r.reach,60)))
    elif name=="College of Lore" and lv>=14:
        for r in choices:
            if not own(r):continue
            turns=[first_event(t,player_attack,lambda e:dict(e,boostMissDie=die)) if i<uses else t for i,t in enumerate(r.turns)]
            if turns!=r.turns:out.append(can_spend(r,"绝伦技艺",turns,"本人的一次失败攻击可用激励补骰。"))
    elif name=="College of Spirits":
        if not close:
            if not aoe:
                spirit=auto(dice(1,die),mod)
                if lv>=10:spirit=save(dice(4,die),dc,"dex")
            elif lv>=15:spirit=save(dice(3,die),dc,"str",targets=3)
            else:spirit=None
            if spirit:
                turns=[[spirit] if i<uses else [fallback(lv)] for i in range(n)]
                out.append(Route("通灵·选定精魂",turns,Access(),30,"附赠消耗激励指定精魂，魔法动作释放。按激励骰面数解锁。","学院能力"))
        if lv>=6:
            for r in choices:
                if own(r) and r.loadout=="施法" and "环）" in r.name:
                    out.append(extra_value(r,"精魂威能",(dice(1,6),0),"每回合本人用位施法时只加一次伤害掷骰。",
                                           only_first_turn="三轮分摊" not in r.name))
    elif name=="College of Swords":
        # Flourishes require the Attack action. Weapon-cantrip Magic actions never qualify.
        dex=primary(lv);strikes=1+int(lv>=6);w=attack(dice(1,8),dex+2*close,dex+pb,weapon="main")
        if not aoe or close:
            for free in (False,True) if lv>=14 else (False,):
                nd=6 if free else die;turns=[]
                for i in range(n):
                    if aoe:
                        event=dict(w,first=dice(1,nd),link=dict(kind="splash",dice=dice(1,nd)),triggerOnly=True)
                    else:event=dict(w,first=dice(1,nd))
                    turns.append([dict(event if free or i<uses else w,count=strikes)])
                out.append(Route("挥砍剑舞" if aoe else "剑舞·额外攻击",turns,Access(),5 if close else 150,
                                 "敏捷主属性；近距决斗风格。仅攻击动作首次命中附加一次激励骰；14级可免费用d6。","学院武器",
                                 occupied=0 if aoe else 1))
    elif name=="College of Whispers" and not aoe:
        nd=2+int(lv>=5)+2*int(lv>=10)+3*int(lv>=15)
        for r in choices:
            if not own(r):continue
            turns=[first_event(t,weapon,lambda e:dict(e,first=e.get("first",[])+dice(nd,6)))
                   if i<uses else t for i,t in enumerate(r.turns)]
            if turns!=r.turns:out.append(can_spend(r,"心灵利刃",turns,"本人回合每轮至多一次命中的武器攻击，消耗一次激励。"))
    elif name=="College of the Moon":
        for r in choices:
            if not own(r):continue
            turns=[first_event(row,player_attack,lambda e:dict(e,edge=True))
                   if i<uses and ba_free(r,i) else row for i,row in enumerate(r.turns)]
            if turns!=r.turns:out.append(can_spend(r,"月蚀隐形",turns,"附赠激励后仅第一击以隐形取得优势，攻击后隐形结束。"))
    return out
