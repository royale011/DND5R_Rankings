"""Concrete source actions, repeat budgets, single-turn boundaries and multi-target delivery."""
import re
from dataclasses import replace
from dpr.resource_matrix.model import Access,Route,attack,auto,dice,save,targets
from extension_damage_weapons import amount,attack_event,opponent,rider
from extension_damage_spells import fallback


def row(name,seq,reach,spend=0,note="",**kw):
    access=kw.pop("access",Access(spend))
    return Route(name,seq,access,reach,note or "由本级已取得的原文能力支付。",kw.pop("kit","职业特性"),**kw)


def direct(s,lane):
    out=[];near=lane.startswith("close");area=lane.endswith("aoe");sus=lane.endswith("sustained")
    count=targets()[s.lv,lane]["count"];rounds=3 if sus else 1;backup,_=fallback(s,lane)
    for ef in s.effects:
        name=ef["name"];kind=ef["kind"]
        if kind!="damage":continue
        if name in ("Headshot","Brand of Castigation","Feed","Master of Hell","Infernal Conduit","Open the Iron Gates") or ef.get("on") in ("creatureEndsTurn",):continue
        radius=ef.get("radius") or ef.get("span");printed=ef.get("range",radius or 5)
        if not isinstance(printed,(int,float)) or not printed:continue
        if (printed<=15)!=near:continue
        if area and not (radius or ef.get("shape") or ef.get("targets") in ("sourceArea","enemiesInArea")):continue
        action=ef.get("action","main")
        if action not in ("main","bonus","passive"):continue
        # A passive line in this parser must have its actual triggering action.
        if action=="passive":continue
        resource=ef.get("resource","");unit=(s.data.get("psiLimit",0) if resource=="psi" else 0)
        psi=s.data.get("psi",0);low=ef.get("minimumPsi",0);high=ef.get("maximumPsi",0)
        if unit and low>unit:continue
        if resource=="psi" and (not unit or not psi):continue
        rank=min(unit,high) if unit else 0
        base=ef.get("amount","")
        if base.startswith("psiSpent*"):pool=dice(rank,int(base.partition("*d")[2]));flat=0
        else:pool,flat=amount(s,base)
        if not pool and not flat:continue
        if "talent" in name:
            if any(r["kind"]=="rider" and r.get("on")=="ownPsionicTalentDamage" for r in s.effects):flat+=s.stat("int")
            if "Mind Thrust" in name and any(r.get("condition")=="activeFocus:Psychic Assault" for r in s.effects):flat+=2
        paid=max(low,rank) if resource=="psi" else 1
        for spend in (0,1):
            if resource=="long" and not spend:continue
            cap=(psi if spend and not sus else psi//2)//max(1,paid) if resource=="psi" else (1 if resource=="long" else rounds)
            if cap<1:continue
            event=save(pool,s.dc,ef["save"][:3],half=bool(ef.get("half")),targets=count,flat=flat) if ef.get("save") else auto(pool,flat,targets=count)
            seq=[]
            for n in range(rounds):
                if n<cap:seq.append(([backup] if action=="bonus" and not area else [])+[event])
                else:seq.append([backup] if not area else [])
            out.append(row(name,seq,printed,spend,f"支付 {paid} {resource or '无位'}，三轮中的每次消耗独立。",conc=bool(ef.get("concentration"))))
    if s.cls=="Illrigger":
        if s.has("Infernal Conduit") and near and not area:
            points=s.data["conduit"]
            for spend in (0,1):
                n=points if spend and not sus else points//2
                if n:out.append(row("Infernal Conduit／Devour",[[save(dice(n,10),s.dc,"con")]]+[[backup] for _ in range(rounds-1)],5,spend,"触及、主动作；同一池每长休恢复。"))
        if s.has("Master of Hell") and not near:
            for wave,stat in (("Inferno","dex"),("Pestilence","con"),("Darkness","con")):
                start=save(dice(10,10),s.dc,stat,targets=count,castFeature="Master of Hell")
                seq=[[start]]
                if sus:
                    start=dict(start,extHellStart=wave=="Inferno");seq=[[start]]
                    if wave=="Inferno":
                        from dpr.resource_matrix.drops import target_after_owner
                        tick=save(dice(2,10),s.dc,"dex",half=False,targets=count,extHellTick=True)
                        seq=[[start,tick],[backup,tick],[backup,dict(tick,triggerChance=target_after_owner(s.lv,lane))]]
                    else:seq+=[[backup],[backup]]
                out.append(row("Master of Hell／"+wave,seq,150,1,"20级、每日一次，本人主动作，在可见150尺处放置50尺半径；即刻双类型10d10，各敌独立豁免，后续燃烧在敌人回合末。"))
    return out


def weapons_with_features(s,lane,base):
    near=lane.startswith("close");area=lane.endswith("aoe");sus=lane.endswith("sustained")
    if area:return []
    out=[];rounds=3 if sus else 1
    for r in base:
        if r.access.gear or r.conc or r.loadout not in ("徒手","单手盾","弓") or "插件" in r.name:continue
        def change(fn):return [[fn(dict(e),i,j) if e.get("kind")=="attack" and not e.get("pet") else e for j,e in enumerate(tr)] for i,tr in enumerate(r.turns)]
        def offer(label,turns,**kw):out.append(r.variant(name=r.name+"／"+label,turns=turns,**kw))
        if s.cls=="Magus" and s.lv>=5:
            from extension_damage_spells import cantrip_events
            for name,dist,can in cantrip_events(s,near):
                if name not in s.legal and name not in s.cantrips:continue
                offer("Sword and Sorcery＋"+name,[[dict(tr[0],count=1),can]+[e for e in tr[1:] if e.get("actionEconomy")=="bonus"] for tr in r.turns if tr],reach=min(r.reach,dist))
        for ef in s.effects:
            n=ef["name"];what=ef["kind"];trigger=ef.get("on","")
            if n in ("Sigil Surge","Coordinated Strike","Overkill","Fisticuffs","Haymaker","School of Hard Knocks","Terrorizing Force"):continue
            if what=="rider" and n in ("Potent Psionics (1d8)","Obsidian Mark","Wolfpack Tactics","Martial Advantage","Fleeting Strikers","Colossus Slayer","Hunter's Prey","Stalker's Fangs","Heavensent","Close Quarters","Brand of Sundering","Wolfpack Tactics","Viscera Launcher"):
                if n=="Potent Psionics (1d8)" and trigger!="weaponHit":continue
                if s.cls=="Ranger (Revised)" and n in ("Colossus Slayer","Hunter's Prey") and s.arm!="archer":continue
                if n=="Brand of Sundering":continue  # separately priced by the actual brand and its first hit
                if n=="Heavensent" and not near:continue
                if n=="Viscera Launcher":continue  # granted attack has its own stat line
                pool,flat=amount(s,ef.get("amount"))
                when={}
                if n=="Hunter's Prey":pool=dice(1,8) if s.cls=="Ranger (Revised)" else r.turns[0][0].get("dice",[])[:1]
                if n=="Brand of Sundering":pool=dice(1,s.data["hemo"])
                if n in ("Hunter's Prey","Colossus Slayer"):when["wounded"]=True
                if n in ("Martial Advantage","Wolfpack Tactics","Fleeting Strikers"):when["chance"]=.65
                if n=="Stalker's Fangs":when["charges"]=1
                if n=="Close Quarters" and not near:continue
                if n=="Heavensent":
                    tr=change(lambda e,i,j:dict(e,flat=e.get("flat",0)+2))
                else:tr=change(lambda e,i,j:rider(e,n,pool,flat,**when))
                if tr!=r.turns:offer(n,tr)
            elif n=="Battle-Fury" and what=="attackAdv" and near:
                offer(n,change(lambda e,i,j:dict(e,edge=True,flat=e.get("flat",0)+s.pb//2)))
            elif n=="Bare Knuckle Boxer" and near and what=="critical":
                offer(n,change(lambda e,i,j:dict(e,crit=ef["minimum"])))
            elif n in ("Seeker's Eye","Challenge","Bullet Time","Brand of the Voracious","Ambusher") and what=="attackAdv":
                if n=="Challenge" and not near:continue
                if n=="Brand of the Voracious" and (not near or "仪式" not in r.name):continue
                if n=="Bullet Time" and near:continue
                if n=="Ambusher":
                    from dpr.resource_matrix.drops import target_after_owner
                    offer(n,change(lambda e,i,j:dict(e,conditionalEdge=target_after_owner(s.lv,lane),edgeKey="initiative") if not i else e))
                else:
                    tr=change(lambda e,i,j:dict(e,edge=True) if n!="Seeker's Eye" or i<2 else e)
                    for i in ([0] if n!="Brand of the Voracious" else []):tr[i]=[e for e in tr[i] if e.get("actionEconomy")!="bonus"]
                    offer(n,tr,access=replace(r.access,spend=max(r.access.spend,int(n in ("Bullet Time","Brand of the Voracious")))))
            elif n=="Eagle Eye [Maneuver]" and not near:
                dice_count,side=s.data["risk"]
                offer(n,change(lambda e,i,j:dict(e,boostMissDie=side,boostMissUses=dice_count,boostMissPayOnMiss=True)))
            elif n=="Fan the Hammer [Maneuver]" and not near and s.printed_weapons[False].get("name") in ("Pistol","Revolver"):
                tr=[[*v,dict(v[0],count=2,actionEconomy="bonus",disadv=True)] for v in r.turns]
                offer(n,tr,access=replace(r.access,spend=1))
            elif n=="Showdown [Maneuver]" and not near:
                e=dict(r.turns[0][0],count=1,dice=[*r.turns[0][0]["dice"],*dice(1,s.data["risk"][1])])
                offer(n,[[e,*r.turns[0]],*r.turns[1:]],access=replace(r.access,spend=1))
        # Ordinary off-turn attacks are registered in the three-round window;
        # a separate participant's turn is absent from owner-turn burst.
        if s.cls=="Monster Hunter" and s.lv>=2 and sus:
            tr=[]
            for i,v in enumerate(r.turns):
                reaction=dict(v[0],count=1,offTurn=True,actionEconomy="reaction",triggerChance=.70)
                tr.append([*v,reaction])
            offer("Studied Response",tr,reach=min(r.reach,60),ledger=r.ledger+" 需亲眼见60尺内怪物发动攻击；每轮有这种机会的基准为70%。")
    return out
