"""Further printed prerequisites and alternatives which materially change a source's six lanes."""
from dataclasses import replace
from functools import lru_cache
import re
from dpr.resource_matrix import engine,spells
from dpr.resource_matrix.model import Access,Route,attack,auto,dice,save,targets,spell_data
from dpr.resource_matrix.subclasses import new_spells,transformation
from extension_damage_spells import bind,fallback,cantrip_events
from extension_damage_weapons import attack_event,rider
from extension_damage_features import row
from extension_damage_contracts import owner_hit
from extension_damage_tactics import allied_weapon


def cast_from(s,lane,names,rank):
    data={n:(r,set()) for n,r in s.spells.items()}
    fn=bind(spells.spell_routes,class_knows=lambda c,l,n:n in names,class_budget=lambda c,l,repeat:() if repeat else (rank,),
            spell_data=lambda:data,extra_blasts=bind(new_spells.extra_blasts,spell_data=lambda:data))
    static=lane.replace("sustained","burst")
    return [r for r in fn(s.cls,s.lv,static,casting_modifier=s.mod) if r.access.spend and not r.access.gear and not r.portable_area and
            len(r.turns)==1 and any(e.get("castSpell") in names for e in r.turns[0]) and not any(e.get("pet") for e in r.turns[0])]


def feature_schedules(s,lane,routes):
    near=lane.startswith("close");area=lane.endswith("aoe");sus=lane.endswith("sustained");n=3 if sus else 1
    out=[];tar=targets()[s.lv,lane];cnt=tar["count"];fallback_hit,_=fallback(s,lane)
    def affordable_attack(route):return not route.access.gear and not route.access.spend and not route.deploy and not route.conc
    weapons=[r for r in routes if r.loadout in ("单手盾","弓","徒手") and affordable_attack(r)]
    if s.cls=="Magus":
        if s.has("Mystic Mark"):
            costs=s.budget(sus)
            if len(costs)>=2:
                # Both ranks are withdrawn before choosing either spell. The
                # first was stored in the preceding hour, not cast this turn.
                first=[r for r in cast_from(s,lane,s.known,costs[0]) if not r.conc]
                second=[r for r in cast_from(s,lane,s.known,costs[1]) if not r.conc]
                rank=lambda r:engine.rough(r,tar)
                if first and second:
                    first=max(first,key=rank);second=max(second,key=rank)
                    seq=[[*first.turns[0],*second.turns[0]]]+[[fallback_hit] for _ in range(n-1)]
                    out.append(row("Mystic Mark／储存"+second.name+"＋"+first.name,seq,min(first.reach,second.reach),1,
                        deploy="ext_mark_ready",kit="施法",note=f"提前一小时内附赠封存{costs[1]}环，已从库存扣除；战斗中附赠释放，主动作实际再施{costs[0]}环。"))
                if not area and second:
                    for r in weapons:
                        tt=[e for e in r.turns[0] if e.get("actionEconomy")!="bonus"]
                        if tt:out.append(r.variant(name="Mystic Mark／储法与武器／"+r.name,turns=[[*tt,*second.turns[0]],*r.turns[1:]],
                                            deploy="ext_mark_ready",access=replace(r.access,spend=1)))
        if s.has("Spell Surge"):
            # The sixth-level spell is fixed when the class grants it, with a
            # slot ≤5 restored. It is not a general sixth-level slot.
            legal={n for n,r in s.legal.items() if r.get("level")==6}
            picked=next((name for name in ("Chain Lightning","Disintegrate","Sunbeam","Harm") if name in legal),None)
            if picked:
                for action in cast_from(s,lane,{picked},6):
                    out.append(action.variant(name="Spell Surge／"+action.name,turns=[action.turns[0]]+[[fallback_hit] for _ in range(n-1)],
                                                ledger=action.ledger+" 固定六环涌动，长休一次。"))
        if s.has("Lesser Spell Surge"):
            for cells in cast_from(s,lane,s.known,max(s.pool,default=1)):
                out.append(cells.variant(name="Lesser Spell Surge／"+cells.name,
                    turns=[cells.turns[0]]+[[fallback_hit] for _ in range(n-1)],ledger="奥术教团每日一次已准备法术，不花位，按实际最高位施放。"))
        if s.has("Nature's Mask"):
            x=bind(transformation.self_form,budget=lambda c,l,r:(4,4),slot_owner=lambda *args:s.cls,
                   form_deployment_weight=lambda *a:0.,access_to=lambda c,l,sp,n:n=="Polymorph")
            for r in x(s.cls,s.lv,lane,None,"Polymorph",4,"Nature's Mask",extra_spells={"Polymorph"}):
                out.append(r.variant(conc=False,ledger="实际每日一次或短休恢复的本人八小时无需专注变形。"+r.ledger,
                                      deploy="ext_nature_form" if "预警" in r.name else ""))
        if not area and (s.has("Doombringer") or s.has("Selenite Mark")):
            for r in weapons:
                tr=[]
                for t in r.turns:
                    rr=[]
                    for e in t:
                        if s.has("Doombringer") and owner_hit(e):e=rider(e,"Reaper's Reward",dice(1,8),charges=s.lv if not sus else s.lv//2)
                        if s.has("Selenite Mark") and owner_hit(e):e=dict(e,rerollFirstMiss=True,extRerollAdvantage=True)
                        rr.append(e)
                    tr.append(rr)
                out.append(r.variant(name=("Doombringer" if s.has("Doombringer") else "Selenite Mark")+"／"+r.name,turns=tr,
                           deploy="ext_mark_ready" if s.has("Selenite Mark") else "",access=replace(r.access,spend=1)))
    if s.cls=="Mystic" and s.has("Arcane Dabbler"):
        picks=("Fireball","Shield","Misty Step") if "作战" in s.person.mode else ("Web","Fireball","Shield")
        for rr in (1,2,3,4,5):
            cost=(2,3,5,6,7)[rr-1]
            if cost>s.data["psiLimit"] or cost>s.data["psi"]:continue
            for x in cast_from(s,lane,set(picks),rr):
                have=s.data["psi"]//2//cost
                turns=[x.turns[0] if j<have else [fallback_hit] for j in range(n)]
                if have:out.append(x.variant(name="Arcane Dabbler／"+x.name,turns=turns,access=Access(int(not sus)),
                    ledger=f"实际已学三枚法术，附赠用{cost}灵能点造{rr}环位再用动作施法，不能超过灵能上限。"))
    if s.cls=="Warlord":
        face=s.data.get("leadDie",0);points=s.data.get("lead",0);cap=s.data.get("leadTurn",0)
        if s.has("Inspired Zeal") or s.has("Savage Momentum") or s.has("Inspired Warrior") or s.has("Punish the Weak"):
            for r in [x for x in routes if "印刷督军" in x.name or "Battlefield Presence" in x.name]:
                seq=[]
                for i,t in enumerate(r.turns):
                    tr=[]
                    for e in t:
                        if e.get("kind")=="attack":
                            if s.has("Inspired Zeal"):e=dict(e,dice=e["dice"]+dice(1,4))
                            if s.has("Inspired Warrior") and not e.get("pet"):e=rider(e,"Inspired Warrior",dice(min(3,max(1,s.stat("cha"))) if i else 1,4),chance=.65 if not i else 1)
                            if s.has("Punish the Weak"):e=rider(e,"Punish the Weak",dice(1,8),crit=False)
                            if s.has("Savage Momentum") and r.access.allies:e=dict(e,extAdvFirst=True)
                        tr.append(e)
                    seq.append(tr)
                out.append(r.variant(name=s.subject.name+"／"+r.name,turns=seq))
        if s.has("Warlord of the Wilds") or s.has("Independent Arcana"):
            # Five druid spells or the specifically unlocked personal arcana.
            picks={"Conjure Animals","Flame Blade","Healing Word","Pass without Trace","Spike Growth"} if s.has("Warlord of the Wilds") else {"Shadow Blade","Phantasmal Force","Counterspell"}
            for rank in range(1,min(4,cap)+1):
                for r in cast_from(s,lane,picks,rank):
                    ev=attack_event(s,near)
                    tr=[[*r.turns[0],*([dict(ev[2],count=1,actionEconomy="bonus")] if ev and not area and s.has("Warlord of the Wilds") else [])]
                        if (i+1)*rank<=points else [fallback_hit] for i in range(n)]
                    out.append(r.variant(name=s.subject.name+"／领袖骰施法／"+r.name,turns=tr,access=Access(1)))
            if s.has("Independent Arcana") and near and not area:
                e=attack(dice(3 if cap>=3 else 2,8),s.stat("dex"),s.pb+s.stat("dex"),count=s.person.attacks)
                out.append(row("Independent Arcana／Shadow Blade",[[e] for _ in range(n)],5,1,
                         note="已选二环法师幻术，附赠施放、专注；三环施放占三枚领袖骰。",conc=True))
    if s.cls=="Gunslinger" and not near and not area:
        _,face=s.data.get("risk",(0,0))
        for r in weapons:
            first=r.turns[0][0] if r.turns[0] else {}
            if not owner_hit(first):continue
            if s.has("Focused Shot"):
                out.append(r.variant(name="Focused Shot／"+r.name,turns=[[dict(t[0],count=1,edge=True,extForceCrit=n)] for t in r.turns],
                                     ledger="放弃整个攻击动作的其他攻击，唯一一发有优势，命中必定暴击。"))
            if s.has("License to Kill"):
                out.append(r.variant(name="License to Kill／"+r.name,turns=[[dict(e,extRisk=face,extRiskLimit=s.pb,extRiskBudget=s.data["risk"][0]) if owner_hit(e) else e for e in t] for t in r.turns],access=replace(r.access,spend=1)))
            if s.has("Ricochet [Maneuver]"):
                out.append(r.variant(name="Ricochet／"+r.name,turns=[[dict(e,rerollFirstMiss=True,extRicochet=face) for e in t if e.get("actionEconomy")!="bonus"] for t in r.turns],access=replace(r.access,spend=1)))
            if s.has("Liar's Dice [Maneuver]"):
                out.append(r.variant(name="Liar's Dice／真实报数被质疑",turns=[[dict(t[0],count=1,damageMultiplier=2),
                        *([dict(t[0],count=t[0]["count"]-1)] if t[0].get("count",1)>1 else []),*[e for e in t[1:] if e.get("actionEconomy")!="bonus"]] for t in r.turns],
                        deploy="ext_bluff_called",access=replace(r.access,spend=1),ledger="明牌报真实骰，事先约定的对手质疑策略；每次占附赠及一枚Risk。"))
        if s.has("Magic Bullet [Maneuver]"):
            actual=attack_event(s,False)
            for r in routes:
                if not actual or r.loadout!="施法" or r.access.gear:continue
                for i,turn in enumerate(r.turns):
                    j=next((j for j,e in enumerate(turn) if e.get("castSpell") in s.known and e["kind"]=="attack"),None)
                    if j is None:continue
                    tr=[list(t) for t in r.turns];w=actual[2];spell=tr[i][j];original=spell.get("count",1)
                    bullet=dict(spell,count=1,bonus=w["bonus"],flat=spell.get("flat",0)+w["flat"],dice=spell["dice"]+w["dice"],attackRollDie=face)
                    tr[i][j:j+1]=[bullet,*([dict(spell,count=original-1)] if original>1 else [])]
                    out.append(r.variant(name="Magic Bullet／"+r.name,turns=tr,access=replace(r.access,spend=1)));break
    return out
