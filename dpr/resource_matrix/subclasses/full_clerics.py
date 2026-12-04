"""Domain-specific routes on the 2024 Cleric chassis."""
from dataclasses import replace

from ..model import Access, Route, attack, auto, budget, cantrip, dice, proficiency, save, spell_data
from .full_helpers import (ability, attach, ba_free, can_spend, circle_ongoing, count,
                           expanded, extra_value, fallback, first_event, own,
                           player_attack, rounds, spell_matches, weapon)


def channel(level,repeated):
    charges=2+int(level>=6)+int(level>=18)
    return max(1,charges//2) if repeated else charges


def save_mod(base, name, edit, uses, *, bonus=False, max_reach=None, special=0, pred=None):
    out=[]
    for r in base:
        if not own(r) or pred and not pred(r):continue
        turns=[];left=uses
        for i,t in enumerate(r.turns):
            row=first_event(t,lambda e:e["kind"]=="save",edit)
            if row!=t and left and (not bonus or ba_free(r,i)):
                left-=1;turns.append(row)
            else:turns.append(t)
        if turns!=r.turns:
            out.append(can_spend(r,name,turns,"每次修正的豁免、一次引导神力／附赠动作分别记账。",
                                 special=special,reach=min(r.reach,max_reach) if max_reach else r.reach))
    return out


def holy_volley(lv,lane):
    """Holy Bolt spends a slot on a feature. A different slot can cast a spell."""
    close=lane.startswith("close");aoe=lane.endswith("aoe");n=rounds(lane)
    mod,hit,dc=ability(lv);group=count(lane);out=[]
    for spend in (0,1):
        pool=list(budget("Cleric",lv,n==3 or not spend))
        if len(pool)<2:continue
        for invert in (False,True):
            ranks=pool.copy()
            seq=[]
            for i in range(n):
                if i>0 and (not spend or len(ranks)<2 or i>=channel(lv,True)):
                    seq.append([fallback(lv)]);continue
                a,b=ranks[:2];del ranks[:2]
                if invert:a,b=b,a
                bolts=1+b
                row=[attack(dice(2,10),mod,hit,count=bolts)] if not aoe else [
                    attack(dice(2,10),mod,hit,count=bolts//group+int(t<bolts%group),target=t)
                    for t in range(min(bolts,group))]
                if close:
                    # Spirit Guardians is a real close-range action and pays concentration.
                    if a<3:continue
                    seq.append([save(dice(a,8),dc,"wis",targets=group),*row])
                else:
                    if a>=5:main=save(dice(10+(a-5)*2,6),dc,"dex",targets=group)
                    elif not aoe:main=attack(dice(a+3,6),0,hit)
                    else:continue
                    seq.append([main,*row])
            if len(seq)==n:
                out.append(Route("终极苦修·圣光齐射",seq,Access(spend),15 if close else 60,
                                 "附赠消耗引导神力与一个法位获得1+环阶枚圣光弹；动作法术另付一个实际法位。射束逐次命中，群体场景分射。",
                                 "领域能力",conc=close))
    return out


def cleric(spec,lv,lane,base):
    name=spec.name;close=lane.startswith("close");aoe=lane.endswith("aoe")
    n=rounds(lane);group=count(lane);mod,hit,dc=ability(lv);pb=proficiency(lv)
    extra=set()
    if name=="Arcana Domain":
        extra={"Acid Splash","Green-Flame Blade"}
        if lv>=17:extra|={"Chain Lightning","Finger of Death","Sunburst","Meteor Swarm"}
    if name=="Nature Domain":extra={"Thunderclap"}
    out=expanded(spec,lv,lane,extra)
    if name in ("Light Domain","Forge Domain") and lv>=7 and not close:
        for spend in (0,1):
            pool=budget("Cleric",lv,n==3 or not spend)
            rank=pool[0]
            if rank<4:continue
            first=save(dice(rank+1,8),dc,"dex",targets=group,castSpell="Wall of Fire")
            tick=auto(dice(rank+1,8),targets=group)
            turns=[[first]]+[[tick,fallback(lv)] for _ in range(n-1)]
            out.append(Route("火墙术",turns,Access(spend),120 if n==1 else 80,
                             "首轮墙出现时逐敌豁免；近灼热面结束回合才受后续伤害。按基线每敌每轮至多一跳。","施法",conc=True))
    choices=base+out
    cd=channel(lv,n==3)
    if name=="Life Domain":return out
    if name=="Arcana Domain":
        out+=save_mod(choices,"顽强法术",lambda e:dict(e,savePenaltyDie=6),cd)
    elif name=="Death Domain":
        if not close:
            out+=circle_ongoing("Cleric",lv,lane,"死云术",5,120,
                                lambda r:save(dice(r,8),dc,"con",targets=group))
        if aoe:
            if close:
                shots=[attack(dice(cantrip(lv),10),0,hit,cantrip=True,target=t) for t in (0,1)]
            else:
                # Cold group targets begin at full HP. Never assume pre-wounded d12s.
                shots=[save(dice(cantrip(lv),8),dc,"wis",half=False,targets=2,flat=mod if lv>=7 else 0)]
            out.append(Route("收割者·双目标死灵戏法",[shots],Access(),5 if close else 60,
                             "处在彼此5尺内的两名目标。远程丧钟按满血d8；近程冻寒之触分别攻击。","职业戏法"))
            if lv>=17:
                if close:e=save(dice(6,10),dc,"con",targets=2)
                else:e=save(dice(9,8),dc,"con",targets=2)
                out.append(Route("高等收割者·双目标",[[e]],Access(),5 if close else 30,
                                 "五环致伤术／枯萎术分别指向两名相邻目标；消耗同一五环位。","施法"))
                if close:
                    out.append(Route("高等收割者·双重疫病术",[[save(dice(11,8),dc,"con",half=False,targets=2)]],
                                     Access(),5,"同时触及彼此相邻的两敌，原生五环疫病术，成功无伤。","施法"))
        elif close:
            for r in choices:
                if not own(r):continue
                turns=[first_event(t,player_attack,lambda e:dict(e,onceBonus={"flat":5+2*lv,"crit":False,"key":"deathTouch"}))
                       if i<cd else t for i,t in enumerate(r.turns)]
                if turns!=r.turns:out.append(can_spend(r,"死亡之触",turns,"一次近战命中后消耗引导神力，固定附伤不随重击翻倍。"))
    elif name=="Discipline Domain":
        if not aoe:
            bolt=attack(dice(2,10),mod,hit,disadv=False)
            out+=attach(choices,"圣光弹",bolt,"附赠及一次引导神力，射程60尺。近距取可在10–15尺工作的法术或近战后退。",bonus=True,limit=cd,max_reach=60)
        if lv>=17:out+=holy_volley(lv,lane)
    elif name=="Forge Domain":
        for r in choices:
            if not own(r):continue
            turns=[[dict(e,bonus=e["bonus"]+1,flat=e.get("flat",0)+1) if weapon(e) else e for e in row] for row in r.turns]
            if turns!=r.turns:
                out.append(can_spend(r,"锻造祝福",turns,"长休为一件非魔法武器赋予+1；与同一武器上原有魔法附魔互斥。",loadout="祝福武器"))
        if close and not aoe:
            for spend in (0,1):
                pool=budget("Cleric",lv,n==3 or not spend)
                rank=pool[0]
                w=attack(dice(1,8)+dice(cantrip(lv)-1,6),mod+1,hit+1,weapon="main",cantrip=True)
                rows=[[dict(w,burn=rank,burnDC=dc)]]+[[w] for _ in range(n-1)]
                out.append(Route("锻造祝福＋炽焰斩",rows,Access(spend),5,
                                 f"魔法动作克敌命中才附赠施展{rank}环炽焰斩。各回合起始受伤后再体质豁免。","祝福武器"))
    elif name=="Grave Domain":
        # Only the cursed target suffers disadvantage, including in an area spell.
        out+=save_mod(choices,"坟墓之路",lambda e:dict(e,saveReroll=True),cd,bonus=True,max_reach=30)
        if not aoe:
            for r in choices:
                if not own(r):continue
                turns=[first_event(t,player_attack,lambda e:dict(e,onceBonus={"flat":lv,"crit":False,"key":"grave"}))
                       if i<cd and ba_free(r,i) else t for i,t in enumerate(r.turns)]
                if turns!=r.turns:out.append(can_spend(r,"坟墓之路·结束诅咒",turns,"每次附赠花引导神力，自己的命中结束诅咒，只加牧师等级固定伤害。",reach=min(30,r.reach)))
        if aoe and lv>=17:
            e=save(dice(6,10),dc,"con",targets=2) if close else save(dice(8+max(budget("Cleric",lv,True))-4,8),dc,"con",targets=2)
            out.append(Route("神圣收割·双目标",[[e]],Access(),5 if close else 30,
                             "引导神力在原施法中增加一名目标；枯萎术在领域法表上，可用高环位。","施法"))
            if close:
                out.append(Route("神圣收割·疫病术",[[save(dice(11,8),dc,"con",half=False,targets=2)]],
                                 Access(),5,"引导神力使五环疫病术触及两目标。","施法"))
    elif name=="Knowledge Domain":
        if not close and not aoe:
            for spend in (0,1):
                pool=budget("Cleric",lv,n==3 or not spend)
                rank=max(pool)
                e=save(dice(rank+1,8),dc,"wis")
                out.append(Route("心灵刺探",[[e]]+[[fallback(lv)] for _ in range(n-1)],Access(spend),80,"动作支付相应环位，后续专注追踪不再造成伤害。","施法",conc=True))
        if lv>=17 and not aoe:
            for r in choices:
                if not own(r) or not ba_free(r,0):continue
                rows=[[dict(e,edge=True) if player_attack(e) else e for e in t] for t in r.turns]
                if rows!=r.turns:out.append(can_spend(r,"神圣预知",rows,"首轮附赠，1小时内本人所有d20检定优势；可消耗六环位恢复。",spend=1))
    elif name=="Light Domain":
        if not close:
            dawn=save(dice(2,10),dc,"con",flat=lv,targets=group)
            r=Route("黎明曙光",[[dawn] if i<cd else [fallback(lv)] for i in range(n)],Access(),30,
                    "每个魔法动作使用一次引导神力，30尺发散，目标各自体质豁免。","领域能力")
            choices=choices+[r];out.append(r)
        if lv>=17:
            fires=("Fireball","Burning Hands","Flame Strike","Conjure Celestial","Spirit Guardians","Fire Storm","黎明曙光","火墙术")
            for r in choices:
                if not own(r) or not spell_matches(r,fires):continue
                for warned in (0,1):
                    seq=[]
                    for i in range(len(r.turns)):
                        source_row=r.turns[i] if warned else r.turns[i-1] if i else []
                        seq.append([dict(e,saveDisadv=True) if e["kind"]=="save" else e for e in source_row])
                    if any(seq):out.append(can_spend(r,"光冕"+("（预警）" if warned else "（冷启）"),seq,
                                        "启动一次魔法动作；60尺内对火焰／光耀法术及黎明曙光豁免劣势。",special=warned,reach=min(r.reach,60)))
    elif name=="Nature Domain" and not close and not aoe:
        if lv>=3 and n==3:
            whip=attack(dice(cantrip(lv),6),0,hit,cantrip=True,
                        onceBonus={"dice":dice(4,4),"crit":False,"key":"spikeDrag"})
            out.append(Route("荆棘丛生＋荆棘之鞭",[[],[whip],[whip]],Access(1,special=1),30,
                             "动作先布地形，再用近战法术命中把一名大型及以下目标拉过10尺；双方位置须持续容纳拉拽。","施法",conc=True))
        if lv>=7:
            vine=attack(dice(4,8),0,hit)
            out.append(Route("纠缠藤＋克敌先击",[[fallback(lv),vine] for _ in range(n)],Access(),80,
                             "四环附赠施放纠缠藤，之后每轮附赠攻击。动作可用耗位为零的戏法。","施法",conc=True))
    elif name=="Order Domain":
        if close and not aoe and lv>=6 and n==3:
            # Command Flee makes the creature move with its own movement on its turn;
            # only the cleric's own reaction is credited, after a failed Wisdom save.
            from ..model import targets
            t=targets()[lv,lane]
            p=max(0,min(1,(dc-1-t["saves"]["wis"])/20))
            op=attack(dice(1,8),3,3+pb,weapon="main",triggerChance=p)
            r=Route("律法化身·命令逃跑",[[fallback(lv),op]]+[[fallback(lv)] for _ in range(n-1)],Access(1),5,
                    "附赠用位施展命令术，动作施不耗位戏法；目标豁免失败且自行离开触及才花本人的反应攻击。","领域能力")
            out.append(r)
    elif name=="Peace Domain" and not aoe:
        for r in choices:
            if not own(r):continue
            for warned in (0,1):
                rows=[]
                for i in range(n):
                    src=r.turns[i] if warned else r.turns[i-1] if i else []
                    rows.append(first_event(src,player_attack,lambda e:dict(e,boostMissDie=4)))
                if any(rows):out.append(can_spend(r,"强化联结"+("（预警）" if warned else "（冷启）"),rows,
                                      "本人和另一合法目标保持30尺；本人动作启动，每回合至多一次加d4。",special=warned))
    elif name=="Shadow Domain":
        if not close:
            for spend in (0,1):
                pool=budget("Cleric",lv,n==3 or not spend)
                if max(pool)>=5:
                    burst=save(dice(5,6),dc,"con",targets=group)
                    bolt=attack(dice(2,6),mod,hit)
                    turns=[[burst] if aoe else [burst,fallback(lv)]]+[[fallback(lv),bolt] for _ in range(n-1)]
                    out.append(Route("虚空爆发",turns,Access(spend),120 if aoe else 60,
                                     "五环附赠启动，首轮动作只用无位戏法。次轮起附赠发射虚空弹；群体只列实际范围伤害。",
                                     "施法",conc=True,occupied=0 if aoe else 1))
                if not aoe:
                    mind=save(dice(max(pool)+1,8),dc,"wis")
                    out.append(Route("心灵刺探",[[mind]]+[[fallback(lv)] for _ in range(n-1)],Access(spend),80,
                                     "环位随两场预算。","施法",conc=True))
                    # The curse is not concentration. A paid turn spends only the
                    # one slot. Under the standard end-of-enemy-turn accounting
                    # the first start-of-turn tick is owed upon a failed initial save.
                    pain=save(dice(max(pool),10),dc,"wis",flat=mod,castSpell="Shadow Word: Pain")
                    if n==3:pain["firstFailExtra"]=dice(1,10)
                    out.append(Route("暗言术：痛",[[pain]]+[[fallback(lv)] for _ in range(n-1)],Access(spend),60,
                                     "首轮支付法位，初始失败计目标回合开始1d10；后续仍有咒伤的存活概率另行保守。","施法"))
                    if lv>=7 and max(pool)>=4:
                        terror=save(dice(max(pool)-2,10),dc,"wis",castSpell="Psychic Horror")
                        out.append(Route("心灵惊骇",[[terror]]+[[fallback(lv)] for _ in range(n-1)],Access(spend),30,
                                         "按实际法位；定身引发的队友收益另计。","施法"))
            choices=base+out
        for r in choices:
            if not own(r):continue
            if spell_matches(r,("Inflict Wounds","Blight","Harm","Dissonant Whispers","心灵刺探","暗言术","心灵惊骇")) and ba_free(r,0):
                out.append(extra_value(r,"暗影形态",(dice(1,6),0),"附赠引导神力，心灵／暗蚀用位法术加一次伤害骰。",only_first_turn=True))
        # The plague damages only one creature after a failed save, even on AoE.
        for r in choices:
            if not own(r) or not any(e["kind"]=="save" for t in r.turns for e in t):continue
            rows=[]
            for i,t in enumerate(r.turns):
                rows.append(first_event(t,lambda e:e["kind"]=="save",lambda e:dict(e,
                          firstFailExtra=e.get("firstFailExtra",[])+dice(1,10))) if i<max(1,mod//2) else t)
            out.append(can_spend(r,"噬灵疫病",rows,"每轮只取一名30尺内目标的失败豁免机会，场均分配感知次长休池。",reach=min(r.reach,30)))
    elif name=="Tempest Domain":
        if not close and lv>=5:
            for spend in (0,1):
                rank=max(budget("Cleric",lv,n==3 or not spend))
                if rank>=3:
                    bolt=save(dice(rank,10),dc,"dex",targets=group)
                    out.append(Route("召雷术",[[bolt] for _ in range(n)],Access(spend),120,
                                     "须有施法空间；每次闪电都消耗魔法动作，普通天气。","施法",conc=True))
            choices=base+out
        for r in choices:
            if not own(r):continue
            known=spell_matches(r,("Thunderwave","Shatter","Destructive Wave","召雷术","Thunderclap"))
            rows=[]
            for i,t in enumerate(r.turns):
                def qualifies(e):
                    if e.get("orbDice"):return not aoe
                    record=spell_data().get(e.get("castSpell",""))
                    types=set(record[0].get("damageInflict",())) if record else set()
                    return e["kind"] in ("save","attack","auto") and (
                            known and not e.get("cantrip") or bool(types) and types<={"lightning","thunder"})
                def maximum(e):
                    if spell_matches(r,("Destructive Wave",)):
                        return dict(e,dice=dice(5,6),flat=e.get("flat",0)+30)
                    change=dict(e,dice=[[a,b,b] for a,b,*_ in e.get("dice",[])])
                    if e.get("orbDice"):
                        # A lightning orb maximized *instead of rolling* makes
                        # no matching d8 rolls. No automatic chain of bounces.
                        change.pop("orbDice");change.pop("maxLeaps",None)
                    return change
                rows.append(first_event(t,qualifies,maximum) if i<cd else t)
            if rows!=r.turns:out.append(can_spend(r,"毁灭之怒",rows,"只最大化当前一次闪电／雷鸣伤害掷骰。破坏波的另一半照掷。"))
    elif name=="Trickery Domain":
        # Cast *as if in the illusion's space*. A genuine touch/emanation spell can reach
        # the fixed 20-ft line even at level 3. Emanations centered on self move with
        # the caster (unlike an instantaneous touch attack), so do not project ongoing auras.
        if not close:
            for spend in (0,1):
                pool=budget("Cleric",lv,n==3 or not spend)
                if not aoe:
                    damage=save(dice(max(pool)+1,10),dc,"con")
                    out.append(Route("幻象代施·致伤术",[[damage]]+[[fallback(lv)] for _ in range(n-1)],Access(spend),30,
                                     "首轮附赠建立30尺幻象，以幻象所在位置进行触及施法。","施法"))
                else:
                    pulse=save(dice(cantrip(lv),6),dc,"con",half=False,targets=3)
                    out.append(Route("幻象代施·光耀真言",[[pulse]],Access(),30,"以幻象的坐标施5尺发散，三只须紧邻幻象。","职业戏法"))
        if (close or lv>=17) and not aoe:
            for r in choices:
                if not own(r) or not ba_free(r,0):continue
                rows=[[dict(e,edge=True) if player_attack(e) else e for e in t] for t in r.turns]
                if rows!=r.turns:out.append(can_spend(r,"幻象佯攻",rows,"附赠建立幻象。旧级本人及幻象同在敌人5尺；17级只需幻象贴身。",reach=min(r.reach,5 if close else 30)))
    elif name=="War Domain":
        if not aoe:
            w=attack(dice(1,8),3,pb+3,weapon="main")
            adds=attach(choices,"战斗祭司",w,"附赠打一击，武器使用身体属性，长／短休感知次。",bonus=True,
                        limit=max(1,mod//2) if n==3 else 1,max_reach=80)
            if lv>=6:
                adds+=attach(choices,"免专注灵体武器",attack(dice(1,8),mod,hit),
                             "一次引导神力替基础二环法术位，首轮起每次武器攻击用附赠，不占专注。",bonus=True,max_reach=60)
            for r in choices+adds:
                if not own(r):continue
                turns=[first_event(t,player_attack,lambda e:dict(e,bonus=e["bonus"]+10)) if i<cd else t for i,t in enumerate(r.turns)]
                if turns!=r.turns and "免专注" not in r.name:
                    out.append(can_spend(r,"引导打击",turns,"引导神力补一次攻击+10；自然1仍失手。"))
            out+=adds
    return out
