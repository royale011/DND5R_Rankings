"""WoW, character options: Heroic Leap spends a Bonus Action and a superiority die."""
from collections import defaultdict
from functools import lru_cache

from ..martial import weapon_routes
from ..model import attack, dice, primary, proficiency, save, targets
from ..opportunity import alternatives
from .martial_common import key_route, route, variant, with_rider, without_ba


def expected_action(sequence, level, armor):
    """Exact untruncated weapon expectation for the foregone BA, including Hew."""
    if not float(armor).is_integer():
        low=int(armor)
        return (1-armor+low)*expected_action(sequence,level,low)+(armor-low)*expected_action(sequence,level,low+1)
    states={(False,False,level>=19):1.0}
    damage=0.
    for event in sequence:
        average=sum(n*sum(max(d,m[0] if m else 1) for d in range(1,s+1))/s for n,s,*m in event["dice"])
        for _ in range(event.get("count",1)):
            new=defaultdict(float)
            for (vex,have_crit,boon),weight in states.items():
                if event.get("whenCrit") and not have_crit:
                    new[vex,have_crit,boon]+=weight
                    continue
                edge=2 if vex or event.get("edge") else 1
                for face in range(1,21):
                    part=weight*((face/20)**edge-((face-1)/20)**edge)
                    crit=face>=event.get("crit",20)
                    natural_hit=crit or face!=1 and face+event["bonus"]>=armor
                    hit=natural_hit or boon
                    if hit:damage+=part*(event["flat"]+(1+int(crit))*average)
                    else:damage+=part*event.get("graze",0)
                    next_vex=bool(hit and event.get("mastery")=="vex" or not hit and event.get("studied"))
                    new[next_vex,have_crit or crit,boon and natural_hit]+=part
            states=new
    return damage


@lru_cache(None)
def leap_cost(level):
    """Fraction of the comparison Attack action actually lost by using a BA."""
    armor=targets()[level,"close_aoe"]["ac"]
    schedules=[r for r in weapon_routes("Fighter",level,"close_burst") if not r.access.spend]
    with_bonus=max(expected_action(r.turns[0],level,armor) for r in schedules)
    without=max(expected_action(without_ba(r.turns[0],0,r,level,"Fighter"),level,armor) for r in schedules)
    counter=max(expected_action(r.turns[0],level,armor) for r,single in alternatives("Fighter",level,"close_aoe",[]) if not single)
    return max(0,with_bonus-without)/counter if counter else 0.


def leap_routes(cls,level,lane,spec=None):
    """Additional legal maneuver portfolios for the published Battle Master."""
    if cls!="Fighter" or spec is None or spec.name!="Battle Master" or level<3 or not lane.startswith("close"):
        return []
    group=lane.endswith("aoe");sustained=lane.endswith("sustained")
    face=12 if level>=18 else 10 if level>=10 else 8
    pb=proficiency(level);mod=primary(level)
    dc=8+pb+mod # Maneuver save allows STR or DEX; physical progression meets it.
    available=(4+int(level>=7)+int(level>=15))//(2 if sustained else 1)
    note="Heroic Leap 占附赠并消耗一枚卓越骰，至多跳自身力量值尺；只有落点5尺内的敌人豁免，成功半伤。"
    if group:
        n=1+sum(level>=x for x in (5,11,20))
        sweep=attack(dice(1,10,3),mod+(pb if level>=4 else 0),pb+mod,weapon="main",
                     link=dict(kind="splash",dice=dice(1,face)),count=n,triggerOnly=True)
        leap=save(dice(1,face),dc,"str",targets=2)
        loss=leap_cost(level)
        single=route("Heroic Leap·落点双敌",[[leap]],5,note+" 对照同一组敌人，按常规武器构筑保留主动作后真正放弃的附赠伤害定权。",occupied=loss)
        combo=route("Heroic Leap＋横扫攻击",[[sweep,leap]],5,note+" 横扫另消耗一骰；常规攻击只有触发横扫的一击入表，其他单体伤害剔除。",occupied=loss,spend=True)
        return [single,combo]
    out=[]
    for base in weapon_routes("Fighter",level,lane):
        if not key_route(base):continue
        for jumps in ({1,min(len(base.turns),available)} if level<15 else {1,len(base.turns)}):
            for free_jump in ((False,True) if level>=15 else (False,)):
                residual=available-(0 if free_jump else jumps)
                if residual<0:continue
                turns=[]
                for i,tr in enumerate(base.turns):
                    jumping=i<jumps
                    part=without_ba(list(tr),i,base,level,"Fighter") if jumping else list(tr)
                    for j,e in enumerate(part):
                        if not e.get("weapon"):continue
                        if level>=15 and not (free_jump and jumping) and j==0:
                            part[j]=with_rider(e,key="不屈战技",dice=dice(1,8))
                        elif residual:
                            part[j]=with_rider(e,key="其余卓越骰",dice=dice(1,face),eachHit=True,charges=residual)
                    if jumping:
                        part.append(save(dice(1,8 if free_jump else face),dc,"str"))
                    turns.append(part)
                out.append(variant(base,"Heroic Leap／"+str(jumps)+"轮",turns,reach=5,note=note))
    return out
