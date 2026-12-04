"""Drops martial routes. The acquisition gate represents a precommitted alternate feat/style."""
from dataclasses import replace
from functools import lru_cache
from .model import Access,Route,attack,cantrip,dice,primary,proficiency,read,save,targets

@lru_cache(None)
def match_cr(cr):
    return tuple(r for r in read("bestiary/bestiary-xmm.json")["monster"] if r["source"]=="XMM" and
                 (r["cr"].get("cr") if isinstance(r["cr"],dict) else r["cr"])==cr)

def sight_eligible(cr):
    population=match_cr(cr)
    # Blind immunity and an alternative within-encounter blindsight sense prevent
    # this payoff. The same actual enemy remains eligible/ineligible throughout.
    return sum("blinded" not in x.get("conditionImmune",()) and not any("blindsight" in s.lower()
               for s in x.get("senses",())) for x in population)/len(population)

@lru_cache(None)
def target_after_owner(lv,lane):
    rows=match_cr(targets()[lv,lane]["cr"])
    # An equal initiative goes to the party in this benchmark. Void Star's
    # native casters use Dex 14 on the standard casting sheet.
    def lost(m):
        rank=m["cr"]
        if isinstance(rank,dict):rank=rank["cr"]
        from fractions import Fraction
        monster_pb=2+max(0,(int(Fraction(rank))-1)//4)
        bonus=(m["dex"]-10)//2+monster_pb*m.get("initiative",{}).get("proficiency",0)
        return sum(a+2>=b+bonus for a in range(1,21) for b in range(1,21))/400
    return sum(lost(m) for m in rows)/len(rows)

def pack_styles(cls,lv,lane,rows,*,bonus=1):
    """Replace the style on a complete legal melee schedule. The same one ally qualifies both bonuses."""
    if not lane.startswith("close") or lane.endswith("aoe") or cls not in ("Fighter","Ranger","Paladin") or lv<(1 if cls=="Fighter" else 2):
        return []
    result=[]
    for r in rows:
        if r.loadout not in ("长柄/重武器","双持","单手盾") or r.access.allies or r.portable_area:continue
        eligible=False;turns=[]
        for tr in r.turns:
            turn=[]
            for e in tr:
                if e.get("kind")!="attack" or e.get("weapon") not in ("main","off","unarmed") or e.get("pet"):
                    turn.append(e);continue
                eligible=True
                hit=dict(e,flat=e["flat"]+bonus)
                if r.loadout=="单手盾":hit["flat"]-=2
                if e.get("weapon")=="off" and e.get("usesAbilityDamage",True):
                    hit["flat"]-=e.get("weaponAbilityMod",primary(lv));hit["usesAbilityDamage"]=False
                for pool in ("dice","hewDice"):
                    if pool in e:hit[pool]=[[n,face,*(1 if m==3 else m for m in minimum)] for n,face,*minimum in e[pool]]
                turn.append(hit)
            turns.append(turn)
        if not eligible or r.loadout=="单手盾":continue  # equal to Dueling at best even with a second user
        tag="pack_peer" if bonus==2 else ""
        def combine(original):return "+".join(sorted(set(filter(None,(*original.split("+"),tag)))))
        result.append(r.variant(name=("同风格盟友" if bonus==2 else "邻敌盟友")+"／协同战斗／"+r.name,
            turns=turns,access=replace(r.access,build=1,allies=1),conditions=combine(r.conditions),deploy=combine(r.deploy),
            ledger=r.ledger+" 已付战斗风格。盟友在目标五尺内且未失能，每击获得相应的协同伤害。"))
    return result

def martial(cls,lv,lane,weapon_rows=None):
    near=lane.startswith("close");area=lane.endswith("aoe");sus=lane.endswith("sustained")
    rows=[];pb=proficiency(lv);mod=primary(lv);rounds=3 if sus else 1
    if cls=="Rogue" and near and not area:
        # A distinct point-buy career with Str 13 to handle Heavy, and Dex
        # 17 at creation. The level-4 GWM half-ASI improves Strength, not Dex.
        dex=3+int(lv>=8)+int(lv>=10)
        for heavy in ([False,True] if lv>=4 else [False]):
            m=dex if heavy else mod
            a=attack(dice(1,8),m+(pb if heavy else 0),pb+m,weapon="main",first=dice((lv+1)//2,6),
                     graze=m,edge=lv>=3,sneakAdv=True,weaponType="weighted chain",weaponObject="main")
            rows.append(Route("配重链·十尺灵巧擦掠"+("／巨武器大师" if heavy else ""),[[a] for _ in range(rounds)],
                Access(build=1),10,"力量13，双手；精准职业精通。稳手瞄准支付附赠且当回合不移动。巨武器大师只给攻击动作的重型命中。","刺剑"))
            # Booming Blade is a Magic action (no GWM Heavy Weapon Mastery).
            # Its original target must be within five feet even with Reach.
            blade=dict(a,dice=[*a["dice"],*dice(cantrip(lv)-1,8)],flat=m,cantrip=True)
            rows.append(Route("加重锁链／轰雷剑"+("／已投入巨武器大师" if heavy else ""),[[blade] for _ in range(rounds)],
                Access(build=1),5,"固定角色以法术学徒取得轰雷剑，实付力量13与稳手瞄准。只计命中段，目标自愿移动的二次伤害另有条件。","刺剑"))
    mastery=cls in {"Fighter","Ranger","Barbarian","Paladin","Rogue"}
    if area and mastery and lv>=4:
        # The two bodies have to align; the second may be at most Large. Only
        # the collision damage is credited when the original swing goes ahead.
        # A 20/60ft ranged check uses a heavy crossbow, never a thrown warhammer.
        m=mod if near or cls in ("Fighter","Ranger") else 1
        if cls=="Rogue" and not near:return rows
        if cls=="Rogue":m=1  # the simple Pitchfork grants Push; uses the actual Str 13 profile
        acc=pb+m+2*int(not near and cls in ("Fighter","Ranger"))
        population=match_cr(targets()[lv,lane]["cr"])
        size=sum(bool(set(r.get("size",()))&set("TSML")) for r in population)/len(population)
        extra=1+int(lv>=5 and cls!="Rogue")+int(cls=="Fighter" and lv>=11)+int(cls=="Fighter" and lv==20)
        tactical=cls=="Fighter" and lv>=9 and not near
        face=6 if cls=="Rogue" else 8 if near or tactical else 10
        attempts=extra if near or tactical else 1
        splash=save(dice(1,10),8+pb+mod,"dex",half=False,targets=2)
        hit=attack(dice(1,face),m,acc,weapon="main",markOnly=True,triggerOnly=True,count=attempts,link=splash,triggerChance=.35*size**2)
        rows.append(Route("移位战斗士·推动两敌相撞",[[hit]],Access(build=1),5 if near else 100,
            "占位只给一次碰撞。先前失手可用同一攻击动作剩余攻击重试。远程重弩遵守装填；9级战士可用战术主宰将长弓精通换为推动。","推动精通",occupied=0))
    if cls in ("Fighter","Ranger") and near and not area:
        if weapon_rows is None:
            from .martial import weapon_routes
            weapon_rows=weapon_routes(cls,lv,lane)
        for b in (1,2):rows+=pack_styles(cls,lv,lane,weapon_rows,bonus=b)
    return rows
