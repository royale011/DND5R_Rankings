"""Druid circle forms, companion commands, spell lists, and self-action costs."""
from dataclasses import replace
from ..model import Access, Route, attack, auto, budget, cantrip, dice, proficiency, save
from .full_helpers import (ability, attach, ba_free, can_spend, circle_ongoing,
                           count, expanded, extra_value, fallback, first_event,
                           own, player_attack, rounds, spell_matches, weapon)


def moon_forms(lv):
    """Frontier of practical XMM beasts. A grappled croc victim cannot be tailed."""
    rows=[("巨蜘蛛",[attack(dice(1,8)+dice(2,6),3,5,pet=True)]),
          ("棕熊",[attack(dice(1,8),3,5,pet=True),attack(dice(1,4),3,5,pet=True)])]
    if lv>=6:
        rows.extend([("巨麋",[attack(dice(2,6)+dice(2,4),4,6,pet=True)]),
                     ("巨蟒",[attack(dice(2,6),4,6,pet=True),save(dice(2,8),14,"str",half=False,flat=4)])])
    if lv>=9:
        rows.append(("巨蝎",[attack(dice(1,6),3,5,pet=True,count=2),attack(dice(1,8)+dice(2,10),3,5,pet=True)]))
    if lv>=12:
        rows.append(("象",[attack(dice(2,8),6,8,pet=True,count=2)]))
    if lv>=15:
        # Start each turn by ending the grapple without an action if necessary.
        # Tail first to avoid selecting the bite's restrained victim with the tail.
        rows.append(("巨鳄",[attack(dice(3,8),5,8,pet=True),attack(dice(3,10),5,8,pet=True)]))
    if lv>=18:
        rows.append(("猛犸",[attack(dice(2,10),7,10,pet=True,count=2)]))
    # The character makes these attacks in beast form on their own turn.
    rows=[(label,[dict(e,ownerForm=True) for e in row]) for label,row in rows]
    if lv>=14:
        rows=[(label,[dict(e,first=dice(2,10)) if e['kind']=='attack' else e for e in row]) for label,row in rows]
    return rows


def druid(spec,lv,lane,base):
    name=spec.name;close=lane.startswith("close");aoe=lane.endswith("aoe");n=rounds(lane)
    mod,bonus,dc=ability(lv);pb=proficiency(lv)
    out=expanded(spec,lv,lane)
    choices=base+out
    if name=="Circle of Dreams":
        return out
    if name=="Circle of the Land":
        if not close:
            nd=2+int(lv>=10)+int(lv>=14)
            area=save(dice(nd,6),dc,"con",targets=count(lane))
            out.append(Route("大地援助",[[area]]+[[fallback(lv)] for _ in range(n-1)],Access(),60,
                             "魔法动作，消耗一次荒野形态。60尺内10尺半径，逐个体质豁免。","结社能力"))
        if lv>=6 and not close and n==3:
            # Arid land grants one free base-level Fireball regardless of previous slot use.
            pool=budget("Druid",lv,True)
            if len(pool)>1 and pool[1]>=3:
                fires=[save(dice(8+pool[0]-3,6),dc,"dex"),save(dice(8,6),dc,"dex")]
                out.append(Route("干旱大地·法术位及自然恢复",[[fires[0]],[fires[1]],[fallback(lv)]],
                             Access(1),80,"首轮支付配对法位；一战免费基础火球，另一战第二枚三环位。","施法"))
        return out
    if name=="Circle of the Moon" and close and not aoe:
        for label,beast in moon_forms(lv):
            rows=[list(beast) for _ in range(n)]
            if lv>=10:
                for i in range(1,n):
                    rows[i]=first_event(rows[i],lambda e:e["kind"]=="attack",lambda e:dict(e,edge=True))
            out.append(Route("月形·"+label,rows,Access(),5,"附赠变形，动作使用野兽数据。月光步从次轮消耗附赠，仅首击优势。","荒野形态",boon=False))
            if lv>=7:
                # Circle spells can be cast in form. From a cold start the first
                # action is Fount of Moonlight and the BA is Wild Shape.
                for warned in (0,1):
                    if not warned and n==1:continue
                    seq=[]
                    for i,row in enumerate(rows):
                        if not warned and not i:
                            seq.append([]);continue
                        seq.append([dict(e,dice=e["dice"]+dice(2,6)) if e["kind"]=="attack" else e for e in row])
                    out.append(Route("月光泉＋月形·"+label,seq,Access(special=warned),5,
                                     "本人用四环位动作施月光泉、附赠荒野形态，专注后每次近战命中加2d6。预警分支先施法。",
                                     "荒野形态",boon=False,conc=True))
            if n!=3:continue
            for r in choices:
                if not own(r) or not r.conc or not r.name.endswith("＋武器戏法"):continue
                # Cast in normal form, then use BA to transform. Non-spell attacks
                # on turns 2/3 leave the first spell's own persistent effect active.
                if not all(any(e.get("cantrip") for e in t) for t in r.turns[1:]):continue
                seq=[list(r.turns[0])]+[[e for e in t if not e.get("cantrip")]+rows[i]
                                       for i,t in enumerate(r.turns[1:],1)]
                out.append(can_spend(r,"月形·"+label,seq,"首轮施法后附赠变形；次轮起用形态多段攻击。",
                                     reach=5,boon=False))
        return out
    if name=="Circle of the Sea" and close and not aoe:
        spray=save(dice(mod,6),dc,"con",half=False)
        # Including a ranged main action with sea wrath is legal only at close range;
        # adjacent ranged attacks may have disadvantage, so keep the native near routes.
        out+=attach(choices,"海洋之怒",spray,"启动及后续每次喷涌各花附赠，只选一只；自愿不推离。",bonus=True,max_reach=10 if lv>=6 else 5)
    if name=="Circle of the Stars":
        arrow=attack(dice(2 if lv>=10 else 1,8),mod,bonus)
        if not aoe:
            out+=attach(choices,"星相弓手",dict(arrow,disadv=close), "附赠开启或续射；近身路线保守计射击劣势。",
                        bonus=True,max_reach=60)
            if not close:
                bolt=attack(dice(4,6),0,bonus)
                uses=min(n,max(1,mod//2))
                out.append(Route("星图·光导箭＋星弓",[[bolt if i<uses else fallback(lv),arrow] for i in range(n)],
                                 Access(),60,"星图免位次数取两场可分配值；附赠形态首轮即可射。","结社能力"))
        if lv>=6:
            # Omen is rolled once for the day; condition on the two equally likely sides.
            # Carry the chance on the added benefit only, never a chance on the whole spell.
            for r in choices:
                if not own(r):continue
                turns=[]
                for i,t in enumerate(r.turns):
                    if i>=max(1,mod//2):turns.append(t);continue
                    turns.append(first_event(t,lambda e:player_attack(e) or e["kind"]=="save",
                               lambda e:dict(e,savePenaltyDie=6,savePenaltyChance=.5) if e["kind"]=="save"
                               else dict(e,boostMissDie=6,boostMissChance=.5)))
                if turns!=r.turns:
                    out.append(can_spend(r,"天象",turns,"长休吉凶各半；以反应为一次攻击补d6或扣减一名目标的豁免，限30尺。",reach=min(30,r.reach)))
    if name=="Circle of Spores":
        face=4+2*sum(lv>=x for x in (6,10,14))
        if close and not aoe and n==3:
            halo=save(dice(1,face),dc,"con",half=False)
            out+=attach(choices,"孢子环伺",halo,"目标在10尺内开始其回合，本人每轮消耗一次反应。",max_reach=10)
            for r in choices:
                if not own(r):continue
                for warned in (0,1):
                    seq=[]
                    for i in range(len(r.turns)):
                        source_turn=i if warned else i-1
                        t=r.turns[source_turn] if source_turn>=0 else []
                        row=[dict(e,dice=e["dice"]+dice(1,6)) if weapon(e) else e for e in t]
                        seq.append(row+[save(dice(2,face),dc,"con",half=False)])
                    out.append(can_spend(r,"共生体"+("（预警）" if warned else "（冷启）"),seq,
                                         "动作进入共生，10分钟且临时HP须保留；每轮反应孢子一次。",special=warned,reach=min(r.reach,10)))
        if lv>=10 and not close and aoe:
            effect=save(dice(2,face),dc,"con",half=False,targets=3)
            for warned in (0,1):
                out.append(Route("扩散孢子"+("（预警）" if warned else "（冷启）"),[[effect]],Access(special=warned),30,
                                 "本人动作启动共生、附赠投出，或预先启动。逐目标每轮开始受伤，每轮至多一次。","结社能力",
                                 occupied=0 if warned else 1))
        if not close:
            out+=circle_ongoing("Druid",lv,lane,"死云术",5,120,
                                lambda rank:save(dice(rank,8),dc,"con",targets=count(lane)))
        if close and not aoe and lv>=6 and n==3:
            zombie=attack(dice(1,8),1,3,pet=True)
            out+=attach(choices,"真菌尸仆",zombie,"预警；刚有一具小／中型兽或类人生物死亡，尸仆只剩1HP且在场。",special=1)
    if name=="Circle of the Shepherd":
        if n==1:
            for r in choices:
                if not own(r) or not ba_free(r,0):continue
                rows=[first_event(t,lambda e:e["kind"]=="attack",lambda e:dict(e,edge=True)) for t in r.turns]
                if rows!=r.turns:out.append(can_spend(r,"鹰图腾",rows,"附赠启动一次每休图腾；反应影响一次攻击。",spend=1))
        # The explicitly summoned four CR2 beasts only appear upon involuntary
        # incapacitation or 0 HP. Do not use the 2014 Conjure Animals swarm for ordinary slots.
        if lv>=14 and not aoe and n==3:
            elk=attack(dice(2,6)+dice(2,4),4,6,count=4,pet=True)
            out.append(Route("忠诚召唤·四头巨麋",[[elk] for _ in range(n)],Access(1,special=2),5 if close else 20,
                             "被打至0HP或非自愿失能才触发，每长休一次；只记四兽攻击，未合并本人的法术。","结社能力",boon=False))
    if name=="Circle of Wildfire":
        blast=save(dice(2,6),dc,"dex",half=False,targets=count(lane))
        jump=save(dice(1,6),dc,"dex",flat=pb,half=False,targets=count(lane))
        seed=attack(dice(1,6),pb,bonus,pet=True)
        end=jump if aoe else seed
        if lane.endswith("burst"):
            # Manifestation itself damages nearby creatures during the caster's
            # action. The spirit's own attack/teleport occurs on its later turn.
            if not close:
                out.append(Route("野火精魂·显现",[[blast]],Access(),30,
                                 "动作在30尺内显现精魂，爆发只含其出现时的2d6，豁免成功无伤。","结社能力"))
            if lv>=6:
                for r in choices:
                    if own(r) and spell_matches(r,("Flame Strike","Burning Hands","Scorching Ray","Fire Storm","Fire Bolt")):
                        improved=extra_value(r,"已召精魂·强化联结",(dice(1,8),0),"精魂在场时本人施火焰法术，一次伤害骰加d8。")
                        out.append(improved.variant(access=replace(improved.access,special=1)))
            return out
        for r in choices:
            if not own(r):continue
            for warned in (0,1):
                rows=[]
                for i in range(len(r.turns)):
                    source_turn=i if warned else i-1
                    cold=source_turn<0
                    src=[blast] if cold else r.turns[source_turn]
                    if not cold and lv>=6 and spell_matches(r,("Fireball","Flame Strike","Burning Hands","Scorching Ray","Fire Storm","Fire Bolt")):
                        if source_turn==0 or "三轮分摊" in r.name:
                            src=first_event(src,lambda e:not e.get("pet"),
                                            lambda e:dict(e,dice=e.get("dice",[])+dice(1,8)))
                    rows.append(list(src)+([end] if cold or ba_free(r,source_turn) else []))
                max_reach=30 if not warned else (60 if not aoe else 30)
                out.append(can_spend(r,"野火精魂"+("（预先召唤）" if warned else "（冷启）"),rows,
                                 "冷启消耗动作和形态，30尺内显现。精魂以附赠指挥；传送离开原位，周围逐目标豁免。",
                                 special=warned,reach=min(r.reach,max_reach)))
    return out
