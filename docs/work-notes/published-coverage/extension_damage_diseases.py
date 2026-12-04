"""Disease on the target's own turn and two independently named daily formulae."""
from dataclasses import replace
from functools import cache
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import Access,attack,dice,save,targets
from dpr.resource_matrix.drops import target_after_owner
from extension_damage_features import row
from extension_damage_weapons import attack_event
from extension_damage_spells import fallback
from extension_damage_branches import cast_from
from extension_damage_tactics import allied_weapon

DISEASES={"Infect","Blood Worm","Pestilence"}

@cache
def affected(key,lv):
    from characters import cards
    from extension_damage_sources import subjects
    if subjects()[key].cls!="Apothecary":return False
    return lv>=19 or any(DISEASES.intersection(set(c.sheet_data[0])|set(c.sheet_data[1])|set(c.sheet_data[2])) for _,c in cards(key,lv))

def paired(s,lane,prior,shared=False):
    if lane!="ranged_sustained" or "Chain Lightning" not in s.formulas or "Disintegrate" not in s.formulas:return []
    tar=targets()[s.lv,lane];baseline=[]
    for spend in (0,1):
        options=[r for r in prior if r.access==Access(spend) and not r.conc and not r.deploy and len(r.turns)==3
                 and r.reach>=60 and "高等配方" not in r.name and all(not e.get("pet") for tr in r.turns for e in tr)]
        if options:baseline.append(max(options,key=lambda r:engine.rough(r,tar)))
    casts={}
    for name in ("Chain Lightning","Disintegrate"):
        opts=cast_from(s,lane,{name},6)
        if not opts:return []
        casts[name]=max(opts,key=lambda r:engine.rough(r,tar))
    out=[]
    for stem in baseline:
        a=casts["Chain Lightning"].turns[0]
        b=stem.turns[0] if shared else casts["Disintegrate"].turns[0]
        opening=[*[dict(e,extFormulaFight=1) for e in a],*[dict(e,extFormulaFight=2) for e in b]]
        label="同环共享一次" if shared else "两个具名六环配方分别每日一次"
        out.append(stem.variant(name=label+"／两场分别首施／"+stem.name,turns=[opening,*stem.turns[1:]],reach=min(60,stem.reach),
             ledger="两场各三轮、各有满血目标。第一场首轮连锁闪电，第二场首轮"+("常规动作" if shared else "解离术")+
             "，均不能再用该具名配方。后两轮保留来自固定卡且已可支付的路线。"))
    return out

def additional(s,lane,prior):
    if not affected(s.key,s.lv):return prior
    result=list(prior);result+=paired(s,lane,prior)
    if lane.endswith("burst") and "Blood Worm" not in s.known:return result
    near=lane.startswith("close");area=lane.endswith("aoe");sus=lane.endswith("sustained")
    target=targets()[s.lv,lane];count=target["count"];rounds=3 if sus else 1
    backup,_=fallback(s,lane);w=attack_event(s,near)
    from extension_damage_conditions import theories
    known=theories(s.lv,s.person.mode);vulnerability=s.lv>=15 and s.has("Mutant Strain") and s.person.mode in ("远征","压制")
    if "Pestilence" in s.known and not near and not lane.endswith("burst") and max(s.pool,default=0)>=3:
        tick=save(dice(3,6),s.dc,"con",half=False,targets=count,extPestilence=True,offTurn=True)
        seq=[]
        for i in range(rounds):
            after=[dict(tick,triggerChance=target_after_owner(s.lv,lane))] if sus and i==2 else [tick]
            main=[]
            if i and not area:
                if vulnerability and w:main=[dict(w[2],count=s.person.attacks,damageMultiplier=2)]
                else:main=[backup]
            elif not i and vulnerability and not area and w and "Interdisciplinary Practice" in known:
                main=[dict(w[2],count=1,actionEconomy="bonus",damageMultiplier=2)]
            seq.append([*main,*after])
        result.append(row("Pestilence／实际敌方回合",seq,90,1,conc=True,
            note="最多三名生物独立在自己回合开始豁免，失败3d6并得一级力竭；每一名的豁免与第三次成功终止分别结算。"))
    if "Blood Worm" in s.known and w and not area:
        actual=max(s.budget(sus),default=0)
        if actual>=4:
            weapon,reach=w[2],w[1]
            if "Anatomical Precision" in known:weapon=dict(weapon,bonus=s.pb+s.mod,flat=s.mod)
            tw=2 if "Surgical Strikes" in known else s.person.attacks
            for ally in ((False,True) if sus else (False,)):
                owner_tick=dict(weapon,extBloodWorm=actual,extWormDC=s.dc,extDystrophy=vulnerability,count=tw,extSeparatePoison=s.mod if "Venomous Instruments" in known else 0)
                unit=dict(allied_weapon(s,near),extBloodWorm=actual,extWormDC=s.dc,extDystrophy=vulnerability,extWormBorrowed=True,offTurn=True)
                seq=[]
                for i in range(rounds):
                    turn=[]
                    if i:turn.append(owner_tick)
                    elif "Interdisciplinary Practice" in known:turn.append(dict(owner_tick,count=1,actionEconomy="bonus"))
                    if ally:turn.append(unit)
                    seq.append(turn)
                if any(seq):result.append(row("Blood Worm／"+("本人及一名盟友" if ally else "本人实际武器命中"),seq,min(30,reach),
                       access=Access(1,allies=int(ally)),conc=True,note="先施法致病。每回合首次武器命中附环级d6坏死并立即体质豁免，成功结束寄生与易伤；只记盟友的伤害增量。"))
    return result
