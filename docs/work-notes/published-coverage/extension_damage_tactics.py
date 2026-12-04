"""Martial class actions and their actual timing, independently of allied normal damage."""
from dataclasses import replace
from functools import lru_cache
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import Access,Route,attack,auto,dice,save,targets
from dpr.resource_matrix.drops import match_cr,target_after_owner
from extension_damage_features import row
from extension_damage_contracts import owner_hit
from extension_damage_weapons import attack_event,rider
from extension_damage_spells import cantrip_events,fallback
from library import plain


def simple_arms(routes):
    return [r for r in routes if r.loadout in ("单手盾","弓","徒手") and not r.access.gear and not r.conc and
            all(e["kind"]=="attack" for t in r.turns for e in t)]


def allied_weapon(s,near,action="额外盟友攻击"):
    # A same-level ordinary ally, without magic arms, free Sneak Attack or a
    # second normal Attack action. Only the extra blow caused by this class.
    mod=3+int(s.lv>=4)+int(s.lv>=8)
    return attack(dice(1,8),mod,s.pb+mod,sourceGrantedActor=True,deployedActor=True,pet=True,
                  ownerTurnReaction=action=="allyReaction",actionEconomy=action)


@lru_cache(None)
def wins_initiative(level,lane,dex):
    cr=match_cr(targets()[level,lane]["cr"])
    return sum(sum(max(a,b)+dex>=c+(m["dex"]-10)//2 for a in range(1,21) for b in range(1,21) for c in range(1,21))/8000 for m in cr)/len(cr)


def ambush_turns(r,opening=.85):
    """One shared initiative gate and a fresh normal owner turn, including its action and BA."""
    special=[dict(e,offTurn=True,ifChanceFlag="sourceAmbuscade") for e in r.turns[0]
             if e.get("actionEconomy")!="bonus" and owner_hit(e)]
    if not special:return r.turns
    main=list(r.turns[0]);main[0]=dict(main[0],newOwnerTurn=True)
    gate=auto([],0,triggerChance=opening,chanceFlag="sourceAmbuscade")
    return [[gate,*special,*main],*r.turns[1:]]


def warlord(s,lane,routes):
    if s.cls!="Warlord":return []
    near=lane.startswith("close");area=lane.endswith("aoe");sus=lane.endswith("sustained");n=3 if sus else 1
    main=attack_event(s,near)
    if not main:return []
    _,reach,e=main;count=s.person.attacks;lead=s.data.get("lead",0);cap=s.data.get("leadTurn",0);face=s.data.get("leadDie",0)
    ally=allied_weapon(s,near);out=[];available=lead
    if s.has("Furious Tempo"):
        e=dict(e,flat=e["flat"]+s.stat("cha"));ally=dict(ally,flat=ally["flat"]+s.stat("cha"))
    if not area:
        for pay in (0,1):
            tr=[]
            for i in range(n):
                hits=dict(e,count=count);a=ally
                if s.has("Martial Advantage"):hits=rider(hits,"Martial Advantage",dice(2,6),chance=.65)
                if s.has("Wolfpack Tactics"):hits=rider(hits,"Wolfpack Tactics",dice(1,12),chance=.65)
                if s.has("Fleeting Strikers"):hits=rider(hits,"Fleeting Strikers",dice(1,10),chance=.60)
                if s.has("Heroic Strike") and near and cap:
                    spend=min(cap,lead//n if sus or not pay else lead)
                    hits=rider(hits,"Heroic Strike",dice(spend,face),charges=n)
                tr.append([hits])
            out.append(row("印刷督军／本人攻击",tr,reach,pay))
        if sus:
            # Presence grants on the recipient's NEXT turn. It cannot be
            # appended to the owner's single-turn burst.
            tr=[]
            for i in range(n):
                line=[dict(e,count=count-1)] if count>1 else []
                a=dict(ally,offTurn=True)
                if s.has("Inspiring Leader"):a["flat"]+=s.pb+s.stat("cha") if i==0 else 0
                line.append(a)
                if lead:
                    spent=min(cap,max(0,lead-i*cap))
                    if spent:line.append(auto(dice(spent,face),triggerChance=.70,offTurn=True))
                tr.append(line)
            out.append(row("Battlefield Presence＋Rallying Mark",tr,reach,access=Access(allies=1),
                note="牺牲本人的一击。盟友下次在自己回合采取攻击动作才多打一击；激励骰只加在盟友实际造成伤害之后。"))
        if s.has("Imperative Order") and cap>=2:
            out.append(row("Urgent Orders／Imperative Order",[[dict(e,count=count),dict(ally,actionEconomy="allyReaction",ownTurn=True,ownerTurnReaction=True)]
                if 2*(i+1)<=lead else [dict(e,count=count)] for i in range(n)],reach,access=Access(spend=1,allies=1),
                note="本人附赠并花两枚领袖骰，盟友真实消耗反应；本人主动作仍可攻击。"))
        if s.has("Whirling Thorns") and near:
            out.append(row("Whirling Thorns",[[dict(e,count=count),dict(e,count=1,actionEconomy="bonus")] for _ in range(n)],reach))
    return out


def wilderness(s,lane,routes):
    if s.cls not in ("Captain","Champion","Warden","Messenger","Treasure Hunter","Scholar","Ranger (Revised)","Ranger (Ambuscade)","Gunslinger","Monster Hunter"):return []
    near=lane.startswith("close");area=lane.endswith("aoe");sus=lane.endswith("sustained");n=3 if sus else 1
    target=targets()[s.lv,lane];num=target["count"];main=attack_event(s,near)
    if not main:return []
    name,reach,e=main;out=[];is_revised=s.cls=="Ranger (Revised)";is_amb=s.cls=="Ranger (Ambuscade)"
    if area:
        if is_revised and s.has("Horde Breaker") and s.arm=="dual":
            out.append(row("Horde Breaker",[[dict(e,target=1,count=1,ringFree=True)]],reach,
                kit="职业特性",occupied=0.,deploy="cleave_pair5" if near else "hunter_ranged_pair",
                note="随同本人的正常攻击，另对首敌五尺内的另一敌人作一次攻击。实际命中与其他范围动作竞争。"))
        if is_revised and s.subject.name=="Hunter Conclave" and s.lv>=11:
            choice=getattr(s.person,"dpr_hunt","") or ("Volley" if s.arm=="archer" else "Whirlwind Attack")
            if (choice=="Volley" and not near) or (choice=="Whirlwind Attack" and near):
                out.append(row(choice,[[dict(e,count=1,target=t) for t in range(num)]],reach,
                    note="固定选其一，每名敌人另掷一次攻击，与同组集中火力比较。"))
        if s.cls=="Warden" and s.subject.name=="Hunter" and s.arm=="dual":
            # The first attack would happen anyway. Only the second actual foe
            # is the additive Goblin-cleaver die; no Cleave weapon is required.
            first=dict(e,markOnly=True,count=1)
            second=dict(e,target=1,ringFree=True,count=1)
            out.append(row("Goblin-Cleaver",[[first,second]],reach,kit="职业特性",occupied=0.,
                           deploy="cleave_pair5" if near else "hunter_ranged_pair"))
        if s.has("Pinball Shot") and not near:
            shot=dict(e,count=1,extChainTarget=True)
            out.append(row("Pinball Shot",[[dict(shot,target=t) for t in range(num)]],reach,1,
                "每次命中才继续向30尺内不同目标弹射；短休或再付两枚Risk。"))
        return out
    for r in simple_arms(routes):
        def put(label,turns,**kw):
            out.append(r.variant(name=label+"／"+r.name,turns=turns,**kw))
        if is_revised:
            # Actual advantage on initiative means weighting the two dice, not
            # permanent advantage on all creatures in all three rounds.
            chance=wins_initiative(s.lv,lane,s.stat("dex"))
            tr=[[dict(e,conditionalEdge=chance,edgeKey="natural-explorer") if i==0 and owner_hit(e) else e for e in t] for i,t in enumerate(r.turns)]
            put("Natural Explorer",tr)
            if near and s.arm=="shield" and s.has("Giant Killer") and sus:
                cr=match_cr(target["cr"]);chance=.7*sum(any(x in ("L","H","G") for x in v["size"]) for v in cr)/len(cr)
                put("Giant Killer",[[*t,dict(t[0],count=1,offTurn=True,triggerChance=chance)] for t in tr])
            if s.has("Foe Slayer"):
                mod=max(0,s.stat("wis"))
                put("Foe Slayer",[[rider(e,"Foe Slayer",[],mod,crit=False) if owner_hit(e) else e for e in t] for t in tr])
        if is_amb:
            if sus:
                put("Ambuscade特殊先行回合",ambush_turns(r),ledger=r.ledger+" 掷先攻并且原本不会受突袭时，独立先制回合只取攻击动作；正常回合仍完整。")
            # Ahead of the normal turn the character may instead use Hide. The
            # actual check is against DC 15. Only the first attack benefits.
            # A justifiable hiding position is not guaranteed on the open grid.
            p=.85*.35*max(0.,min(1.,(21+s.stat("dex")+s.pb*int(s.person.trained("Stealth"))-15)/20))
            if p and r.turns[0]:
                first=r.turns[0][0];cnt=first.get("count",1)
                head=[dict(first,count=1,conditionalEdge=p,edgeKey="sourceAmbushHide"),
                      *([dict(first,count=cnt-1)] if cnt>1 else []),*r.turns[0][1:]]
                put("Ambuscade先藏／通常回合首击", [head,*r.turns[1:]],ledger=r.ledger+" 特殊回合先藏，普通回合只有第一次实际攻击获得隐匿优势。")
        if s.has("Surge of Vigour"):
            extra=[dict(e,actionEconomy="bonus") for e in r.turns[0] if e.get("actionEconomy")!="bonus"]
            put("Surge of Vigour",[[*[e for e in r.turns[0] if e.get("actionEconomy")!="bonus"],*extra],*r.turns[1:]],access=replace(r.access,spend=1))
        if s.has("Bright Blade") and near:
            put("Bright Blade",[[dict(e,bonus=e["bonus"]+max(1,s.stat("cha"))) for e in t if i or e.get("actionEconomy")!="bonus"]
                               for i,t in enumerate(r.turns)])
        if s.has("Mighty Shot") and not near:
            tr=[]
            for tt in r.turns:
                val=[]
                for j,ev in enumerate(tt):
                    if j==0:
                        die=ev["dice"][0][1]
                        val.append(dict(ev,count=1,extAimPenalty=die,dice=ev["dice"]+dice(2,die)))
                        if ev.get("count",1)>1:val.append(dict(ev,count=ev["count"]-1))
                    else:val.append(ev)
                tr.append(val)
            put("Mighty Shot",tr)
        if s.has("True Shot") and not near and s.person.attacks>1:
            put("True Shot",[[dict(t[0],count=1,extForceCrit=s.lv),*( [dict(t[0],count=s.person.attacks-2)] if s.person.attacks>2 else [])] for t in r.turns])
        if s.cls=="Warden" and s.subject.name=="Forayer":
            put("Ambusher＋Sneak Attack",[[dict(ev,first=dice(2 if s.lv>=7 else 1,6),sneakAdv=True,
                                conditionalEdge=target_after_owner(s.lv,lane) if i==0 else 0,edgeKey="forayer-first") for ev in t] for i,t in enumerate(r.turns)])
        if s.cls=="Warden" and s.subject.name=="Hunter" and s.arm in ("heavy","shield"):
            fraction=sum(any(x in ("L","H","G") for x in m['size']) for m in match_cr(target['cr']))/len(match_cr(target['cr']))
            put("Troll-Killer",[[*t,dict(t[0],count=1,triggerChance=fraction)] for t in r.turns])
        if s.cls=="Gunslinger" and not near and s.lv>=2:
            total,side=s.data["risk"]
            # A free first or second attack is never created by a Risk die
            # unless a printed maneuver actually grants it.
            if s.has("Critical Shot") and s.has("Headshot"):
                put("Headshot／保留额外Risk",[[dict(ev,extHead=1+total//3) for ev in t] for t in r.turns],access=replace(r.access,spend=1))
        if s.has("Deadly Redirect") and near:
            put("Close Quarters／Deadly Redirect",[[rider(ev,"Close Quarters",dice(3,6)) for ev in t] for t in r.turns])
    return out
