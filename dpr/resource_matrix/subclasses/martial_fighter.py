"""Fighter subclass features including the separate EGW calibration case."""
import re
from functools import lru_cache
from ..model import Access, attack, auto, dice, primary, proficiency, save
from .martial_common import actual_extra_attack, attacks, key_route, one_rider, route, transform, variant, with_rider, without_ba

AUDIT={
 "Sorrow Knight":"空际远坠。哀击只在武器攻击命中后支出，每次命中最多一枚，短长休回满。战术转移的十尺群伤另需回气和附赠动作，每休一次显形。",
 "Arcane Archer":"AU魔射手按新版智力次数和6/8/10/12面魔射骰，普通目标上比较穿透射击与爆裂射击；后者先命中才产生共享伤害。只限弹药武器。",
 "Banneret":"FRHoF旗将的发令、优势与攻击由盟友执行，自身六项沿用；集体恢复及如潮发令归队伍支援。",
 "Purple Dragon Knight (Banneret)":"SCAG版激励如潮用盟友的反应攻击，治疗及不屈共享不改变本人的伤害。",
 "Battle Master":"逐等级用4/5/6颗卓越骰，每击最多一式。比较精准补失、命中伤害及横扫邻敌；15级每轮一颗免费d8。回应式反击取决于对手。",
 "Cavalier":"不移印记追加攻击要目标先伤队友，次回合交附赠；控线、警戒守卫取决于敌人走位。15级冲锋在命中后另核力量豁免。",
 "Champion":"19–20、15级18–20的重击阈值。10级每回合英雄激励只重掷一次失手；天生20触发的斩首仍只限自然20。",
 "Echo Knight":"EGW合作方单列。显现占附赠，释放化身按体质次数、每个攻击动作最多追加一次近战；如潮多一个动作。回音使分身位置上的近战可送到20尺。",
 "Eldritch Knight":"奥法骑士复用专门的三分之一施法、一换戏法、两换低环与奥法打击实测底盘。",
 "Psi Warrior":"灵能打击自身30尺、每回合一次、体现在命中后的独立骰及智力定值，不翻重击；灵能骰池在持续两战间分摊。",
 "Rune Knight":"巨人之力以附赠开，每轮首次命中增加1d6/8/10；火焰符文命中后另加2d6并作力量豁免。拘束效果不能视为无条件持续。",
 "Samurai":"战意附赠替代柄击/双持，按长休三次在两战间分摊。15级燕返每回合用一次既有优势换一击；18级生死流转须先跌至0 HP。",
}

@lru_cache(None)
def sight_eligible(cr,distance):
    from ..drops import match_cr,sight_eligible as adjacent_sight
    if distance<=5:return adjacent_sight(cr)
    population=match_cr(cr)
    def uses_sight(m):
        if "blinded" in m.get("conditionImmune",()):return False
        for sense in m.get("senses",()):
            seen=re.search(r"blindsight (\d+)",sense,re.I)
            if seen and int(seen[1])>=distance:return False
        return True
    return sum(uses_sight(m) for m in population)/len(population)

def routes(spec, lv, lane, base):
    name=spec.short
    near=lane.startswith("close"); area=lane.endswith("aoe"); sus=lane.endswith("sustained")
    pb=proficiency(lv); mod=primary(lv); n=1+sum(lv>=x for x in (5,11,20))
    rounds=3 if sus else 1
    num=2 if near else 3
    out=[]
    if name=="Sorrow Knight":
        face=12 if lv>=15 else 10 if lv>=10 else 8
        pool=5 if lv>=15 else 4 if lv>=10 else 3
        if not area:
            from ..model import targets
            budget={"pairCharges":pool} if sus and pool%2 else {"charges":pool//(2 if sus else 1)}
            def strike(turn,i,r):
                cr=targets()[lv,lane]["cr"]
                sight=(0 if lv<10 else sight_eligible(cr,min(r.reach,15)) if near else
                       .65*sight_eligible(cr,20)+.35*sight_eligible(cr,60) if r.reach>=60 else sight_eligible(cr,20))
                def earn(e):
                    if e.get("weapon") not in ("main","off"):return e
                    hit=with_rider(e,key="哀击",dice=dice(1,face),eachHit=True,**budget,
                                   **({"blindingDC":8+pb+(2 if lv<14 else 3)} if sight else {}))
                    return dict(hit,sorrowSight=sight) if sight else hit
                return attacks(turn,earn)
            out+=transform(base,"哀击／失落",strike)
            if near and lv>=7:
                dc=8+pb+(2 if lv<14 else 3)
                for r in filter(key_route,base):
                    for fright in (False,True):
                        turns=[]
                        for i,turn in enumerate(r.turns):
                            if i:
                                turns.append(strike(turn,i,r))
                                continue
                            usual=strike(turn,i,r)
                            free=without_ba(list(turn),i,r,lv,"Fighter")
                            if fright:
                                paid=attacks(free,lambda e:dict(with_rider(e,key="哀击",dice=dice(1,face),
                                    eachHit=True,**budget),markSpellTurn=True) if e.get("weapon") in ("main","off") else e)
                            else:
                                paid=strike(free,i,r)
                            q=save(dice(1,face),dc,"wis",spell=fright)
                            if sus:
                                # One Second Wind can invoke the fear appearance per
                                # rest. In the other fight the original bonus attack
                                # or setup remains available.
                                # Reuse the shared equipment/party scorer's historical
                                # name for a uniformly paired two-fight resource.
                                paid=[dict(e,tableKey="圣武士两战资源",tableSides=2,tableFace=1) for e in [*paid,q]]
                                usual=[dict(e,tableKey="圣武士两战资源",tableSides=2,tableFace=2) for e in usual]
                                turns.append([*paid,*usual])
                            else:turns.append([*paid,q])
                        out.append(variant(r,"绝望打击／"+("惧意后可怖面相" if fright else "失落后可怖面相"),
                            turns,spend=None if sus else True,
                            note="武器动作后，以回气支付附赠再显形。被惧意标记的一个目标对下一次豁免劣势。每休一次；本轮去掉原附赠攻击。"))
        elif near and lv>=7:
            q=save(dice(1,face),8+pb+(2 if lv<14 else 3),"wis",targets=num)
            out.append(route("战术转移·恐惧显形",[[q]],10,"花一份回气与附赠动作移动后显形，半伤，不消耗哀击骰。",occupied=0,spend=True))
            # Compare casting the BA before attacking with making one actual
            # attack first to pay for Dread. Exclude that attack's HP from
            # the two-target credit, including its Despairing Strike die.
            hit=attack(dice(1,8),mod,pb+mod,weapon="main",markOnly=True,markSpellTurn=True,
                       onceBonus={"key":"哀击","dice":dice(1,face),"charges":1})
            out.append(route("绝望打击后可怖面相",[[hit,dict(q,spell=True)]],10,
                "先攻击并在命中后花一枚骰给该目标惧意，再以附赠回气显形；第二名目标独立正常豁免。",occupied=0,spend=True))
    if name=="Arcane Archer" and not near:
        face=6+2*sum(lv>=x for x in (10,15,18))
        if area:
            arrow=attack(dice(1,8),mod+(pb if lv>=4 else 0),pb+mod+2,weapon="main",
                         link=auto(dice(2,face),targets=num),triggerOnly=True,count=n)
            out.append(route("爆裂射击",[[arrow]],150,"先命中才触发十尺群伤，中心箭与共用爆裂骰分开。",occupied=0))
            puncture=save(dice(1,8)+dice(2,face),8+pb+2,"dex",flat=mod+(pb if lv>=4 else 0),targets=num)
            out.append(route("一换穿透射击",[[puncture]],30,"箭替一次攻击，30尺直线，成功减半。"))
        else:
            # Beguiling shot is a weapon damage rider, unlike the explosion after the hit.
            out+=one_rider(base,"魅惑射击",dice(2,face),accepts=lambda r:r.loadout in ("弓","弩"),
                           charges=(2+int(lv>=10))//2 if sus else 2,rounds=rounds)
    if name=="Battle Master":
        faces=12 if lv>=18 else 10 if lv>=10 else 8
        pool=(4+int(lv>=7)+int(lv>=15))//(2 if sus else 1)
        if area and near:
            e=attack(dice(1,10,3),mod+(pb if lv>=4 else 0),pb+mod,weapon="main",
                     link=dict(kind="splash",dice=dice(1,faces)),count=n,triggerOnly=True)
            out.append(route("横扫攻击",[[e]],5,"同一攻击骰能命中邻近第二目标，次目标只受卓越骰。二者模板AC相同。",occupied=0))
        if not area:
            out+=one_rider(base,"卓越战技逐击附伤",dice(1,faces),eachHit=True,charges=pool)
            out+=transform(base,"精准攻击",lambda t,i,r:attacks(t,lambda e:dict(e,boostMissDie=faces,
                                    boostMissUses=pool,boostMissPayOnMiss=True)))
            if lv>=15:
                def relentless(tr,i,r):
                    seq=[]
                    for j,e in enumerate(tr):
                        if not e.get("weapon"):
                            seq.append(e);continue
                        # A legal fixed policy: free d8 on first swing, expend one die
                        # on each following hit. Never put two maneuvers on one hit.
                        v=(dict(e,onceBonus=dict(dice=dice(1,8),key="不屈战技")) if j==0 else
                           with_rider(e,key="付费战技",dice=dice(1,faces),eachHit=True,charges=pool))
                        seq.append(v)
                    return seq
                out+=transform(base,"不屈与付费战技",relentless)
    if name=="Champion" and not area:
        out+=transform(base,"勇士重击",lambda tr,i,r:attacks(tr,lambda e:dict(e,crit=18 if lv>=15 else 19,
                                                                              rerollFirstMiss=lv>=10,
                                                                              rerollOne=lv>=10)))
    if name=="Cavalier" and near and not area:
        if sus:
            for r in base:
                if not key_route(r):continue
                turns=[r.turns[0]]
                for i,tr in enumerate(r.turns[1:],1):
                    # Enemy damage to someone else is conditional; only the new
                    # attack is available on that branch, no extra bonus action.
                    hit=actual_extra_attack(tr,"bonus",flat=lv//2,edge=True,triggerChance=.5)
                    turns.append([*without_ba(list(tr),i,r,lv,"Fighter"),hit] if hit else tr)
                out.append(variant(r,"印记反击",turns,setup=True,note="已命中并标记的敌人在下一回合前伤害队友，条件概率取半。"))
        if lv>=15:
            out+=transform(base,"冲锋击倒",lambda tr,i,r:[dict(e,topple=8+pb+mod,toppleStat="str",proneAdv=True)
                          if j==0 else dict(e,proneAdv=True) for j,e in enumerate(tr)],
                          setup=True,note="需要10尺直线助跑。")
    if name=="Echo Knight" and not area:
        from ..martial import weapon_routes
        if near:
            candidates=[r for r in base if r.loadout in ("长柄/重武器","双持")]
        else:
            candidates=[r for r in weapon_routes("Fighter",lv,lane.replace("ranged","close")) if r.loadout=="长柄/重武器"]
        for r in candidates:
            turns=[]; available=1 if sus else 3
            for i,t in enumerate(r.turns):
                tr=without_ba(list(t),i,r,lv,"Fighter") if i==0 or not near else list(t)
                if available:
                    count=min(available,2 if i==0 and "如潮" in r.name else 1)
                    # Unleash Incarnation is a melee attack inside the same Attack action.
                    tr.extend([dict(t[0],count=1)]*count); available-=count
                turns.append(tr)
            out.append(variant(r,"释放化身",turns,reach=5 if near else 30,note="首轮附赠显现并移动回音，体质+3。"))
    if name=="Psi Warrior" and not area:
        face=6+2*sum(lv>=x for x in (5,11,17))
        for r in base:
            if not key_route(r):continue
            tr=[attacks(t,lambda e:with_rider(e,key="心灵打击",dice=dice(1,face),crit=False,flat=2,
                       charges=pb if sus else 2*pb)) for t in r.turns]
            out.append(variant(r,"灵能打击",tr,reach=min(r.reach,30)))
    if name=="Rune Knight" and not area:
        face=10 if lv>=18 else 8 if lv>=10 else 6
        for r in base:
            if not key_route(r):continue
            for fire in (False,True):
                turns=[]
                for i,t in enumerate(r.turns):
                    part=without_ba(list(t),i,r,lv,"Fighter") if i==0 else list(t)
                    def mod_rune(e):
                        e=with_rider(e,key="巨人之力",dice=dice(1,face))
                        if fire:return with_rider(e,key="火焰符文",dice=dice(2,6),charges=(2 if lv>=15 else 1))
                        return e
                    turns.append(attacks(part,mod_rune))
                # One invocation per short rest before 15 cannot be spent in both fights.
                if not (fire and sus and lv<15):
                    out.append(variant(r,"巨人之力"+("＋火焰符文" if fire else ""),turns,spend=fire))
    if name=="Samurai" and not area:
        for r in base:
            if not key_route(r):continue
            turns=[]
            for i,tr in enumerate(r.turns):
                usable=1 if sus else 3
                if i>=usable:
                    turns.append(tr);continue
                part=without_ba(list(tr),i,r,lv,"Fighter")
                part=attacks(part,lambda e:dict(e,edge=True))
                if lv>=15 and part:
                    part=[dict(part[0],edge=False,noAdv=True),dict(part[0],count=1),*part[1:]]
                turns.append(part)
            out.append(variant(r,"战意"+("＋燕返" if lv>=15 else ""),turns))
    return [*base,*out]
