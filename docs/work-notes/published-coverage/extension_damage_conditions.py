"""Named choices whose trigger, target, slot or preparation differs from the generic action."""
from dataclasses import replace
from functools import lru_cache
from dpr.resource_matrix.model import Access,attack,auto,dice,save,targets
from dpr.resource_matrix.drops import target_after_owner
from extension_damage_features import row
from extension_damage_weapons import attack_event,rider,opponent
from extension_damage_contracts import owner_hit
from extension_damage_spells import fallback
from books import assets
from casting_book import raw_table,base_subject


@lru_cache(None)
def theories(level,mode):
    if level<2:return ()
    order={
      "临床":("Caustic Formulae","Interdisciplinary Practice","Anatomical Precision","Surgical Strikes","Venomous Instruments","Rapid Response","Adrenaline Surge","Vital Signs","Acquired Tolerance","Inoculation","Putrefaction"),
      "远征":("Anatomical Precision","Surgical Strikes","Venomous Instruments","Interdisciplinary Practice","Vivisection","Caustic Formulae","Subject Preparation","Acquired Tolerance","Noxious Blood","Putrefaction","Inoculation"),
      "控制":("Critical Condition","Caustic Formulae","Toxicology","Nerve Agent","Subject Preparation","Interdisciplinary Practice","Virulence","Putrefaction","Acquired Tolerance","Inoculation","Rapid Response")}
    name=next((k for k in order if k in mode),"控制")
    actual=assets("GuideDrakkenheim","optionalfeature")
    chosen=[]
    for lv in range(2,level+1):
        limit=int(raw_table(base_subject("Apothecary"),lv,"Theories Known"))
        available=[n for n in order[name] if n in actual and all(not p.get("level") or p["level"]<=lv for p in actual[n].get("prerequisite",[]))]
        if len(available)<limit:
            available.extend(n for n,r in actual.items() if "ET" in r.get("featureType",[]) and n not in available
                             and all(not p.get("level") or p["level"]<=lv for p in r.get("prerequisite",[])))
        best=available[:limit]
        add=limit-len(chosen)
        for n in best:
            if add and n not in chosen:chosen.append(n);add-=1
        missing=[n for n in best if n not in chosen]
        if missing:
            old=next((n for n in reversed(chosen) if n not in best),None)
            if old:chosen[chosen.index(old)]=missing[0]
    return tuple(chosen)


def conditioned(s,lane,routes):
    near=lane.startswith("close");area=lane.endswith("aoe");sus=lane.endswith("sustained")
    rounds=3 if sus else 1;target=targets()[s.lv,lane];out=[]
    if s.cls=="Apothecary":out+=formula_theories(s,lane,routes)
    if s.cls=="Pugilist" and near and not area and s.has("Dig Deeper"):
        for r in routes:
            if r.loadout!="徒手" or r.conc or r.access.gear:continue
            seq=[[dict(e,extHardKnocks=True) if owner_hit(e) else e for e in tr if i or e.get("actionEconomy")!="bonus"] for i,tr in enumerate(r.turns)]
            out.append(r.variant(name="Dig Deeper／"+r.name,turns=seq,access=replace(r.access,spend=1),
                       ledger="首轮原附赠让给Dig Deeper，第二个不同的命中才再收一枚硬碰硬骰。"))
    if s.cls=="Magus" and s.has("Open the Iron Gates") and near and not lane.endswith("burst"):
        event=auto(dice(1,6),targets=target["count"],extGates=1,offTurn=True)
        if area:
            out.append(row("Open the Iron Gates／目标回合开始",[[event]],15,1,kit="附赠范围",
                         note="近身目标在30尺自源区域内开始回合。AOE按敌人接下来的首个回合；爆发窗口截至本人回合结束。"))
        else:
            for r in routes:
                if r.loadout not in ("单手盾","弓","徒手") or r.access.gear or r.conc:continue
                seq=[[*[e for e in tr if i or e.get("actionEconomy")!="bonus"],dict(event,
                    triggerChance=target_after_owner(s.lv,lane) if i==rounds-1 else 1)] for i,tr in enumerate(r.turns)]
                out.append(r.variant(name="Open the Iron Gates／"+r.name,turns=seq,access=replace(r.access,spend=1)))
    if s.cls=="Magus" and s.has("Jade Mark") and not area:
        for r in routes:
            if "Mystic Mark" not in r.name and "Enspell" not in r.name:continue
            seq=[[dict(e,extJade=True) if owner_hit(e) else e for e in tr] for tr in r.turns]
            out.append(r.variant(name="Jade Mark／"+r.name,turns=seq))
    if s.cls=="Kindred":
        weapon=attack_event(s,near);fallback_event,_=fallback(s,lane)
        if near and not lane.endswith("burst") and s.has("What Goes Bump in the Night") and s.data["blood"]>=3:
            attacks=[attack(dice(2,4),0,4,target=j%target["count"],pet=True,deployedActor=True,extSwarmOrdinal=j) for j in range(5)]
            for warm in (False,True):
                seq=[[*([] if area or not warm and not i else [fallback_event]),*attacks] for i in range(rounds)]
                out.append(row("Lord of Vermin／真实1d4+1群蝠"+("（已召）" if warm else "（冷启）"),seq,5,1,
                               deploy="ext_vermin" if warm else "",occupied=float(not warm) if area else 1.,
                               note="三点血、每休一次，召唤一小时。每场共同掷1d4+1决定数量，群蝠在独立回合造成伤害。"))
        if near and not area and s.has("Puissant Might") and weapon:
            _,reach,e=weapon
            face=e["dice"][0][1];delta=2 if e.get("attackAbility")=="str" else 0
            e=dict(e,dice=e["dice"]+dice(2,face),bonus=e["bonus"]+delta,flat=e["flat"]+delta)
            out.append(row("Puissant Might／Beast",[[dict(e,edge=True),e] for _ in range(rounds)],reach,
                       note="18级力量提高4，上限30；每次近战武器或徒手命中多两枚该武器骰。"))
        if not near and s.has("Shadow Mastery") and s.data["blood"]>=2:
            e=save(dice(3,6),s.dc,"str",targets=target["count"],half=False)
            out.append(row("Shadow Mastery／Arms of Ahriman",[[e]]+[[fallback_event,e] for _ in range(rounds-1)],90,
                       conc=True,note="两点血施放本人专注的黑触手，区域真实保留。同一目标同一回合仅触发一次。"))
        if not area and sus and s.has("Crush Weakness") and s.data["blood"]>=2:
            for r in routes:
                if r.access.gear or r.access.allies or r.conc or r.loadout=="独立物品":continue
                seq=[[*(tr),auto(dice(4,8),offTurn=True,triggerChance=.5)] if 2*(i+1)<=s.data["blood"] else list(tr)
                     for i,tr in enumerate(r.turns)]
                out.append(r.variant(name="Crush Weakness／"+r.name,turns=seq,reach=min(r.reach,10 if near else 30),
                                 access=replace(r.access,spend=1),ledger="每反应2点血。仅在10尺失手或30尺豁免失败的时段可兑现。"))
    if "Silvery Barbs" in s.known:
        free="Silvery Barbs" in s.person.sheet_data[2]
        for r in routes:
            if r.loadout!="施法" or r.access.gear:continue
            seq=[];used=0
            for turn in r.turns:
                spells={e.get("castSpell") for e in turn if e.get("castSpell")}
                paid=any(s.spells.get(k,{}).get("level",0)>0 for k in spells)
                eligible=(not paid and len(s.budget(sus))>used) or free and not used
                tr=[];trigger=False
                for e in turn:
                    if eligible and not trigger and e["kind"]=="save" and e.get("castSpell") in s.known:
                        e=dict(e,saveReroll=True);used+=1;trigger=True
                    tr.append(e)
                seq.append(tr)
            if used:out.append(r.variant(name="Silvery Barbs／"+r.name,turns=seq,reach=min(r.reach,60),
                access=replace(r.access,spend=1),ledger="视线60尺，一个成功豁免触发本人的反应。已花位回合只批真实的免槽次数。"))
    return out


def formula_theories(s,lane,routes):
    options=theories(s.lv,s.person.mode)
    if not options:return []
    near=lane.startswith("close");area=lane.endswith("aoe");sus=lane.endswith("sustained")
    rounds=3 if sus else 1;out=[];hand=attack_event(s,near)
    weapon=None
    if hand:
        _,reach,weapon=hand
        if "Anatomical Precision" in options:
            weapon=dict(weapon,bonus=s.pb+s.mod,flat=s.mod,attackAbility="int")
        if "Surgical Strikes" in options:weapon=dict(weapon,count=2)
        if "Venomous Instruments" in options:weapon=dict(weapon,flat=weapon["flat"]+s.mod)
        if "Vivisection" in options:weapon=dict(weapon,crit=19)
        if not area:out.append(row("Esoteric Theories／实际兵器",[[weapon] for _ in range(rounds)],reach))
    for r in routes:
        if r.loadout!="施法" or r.access.gear or r.deploy:continue
        slots=list(s.budget(sus or not r.access.spend))
        spent=sum(len({e.get("castSpell") for e in tr if e.get("castSpell") in s.known and
                         0<s.spells.get(e["castSpell"],{}).get("level",0)<=5}) for tr in r.turns)
        charges=max(0,len(slots)-spent);seq=[];changed=False
        for tr in r.turns:
            tt=[];used=False;spellaction=False
            for e in tr:
                name=e.get("castSpell")
                if name in s.known and not e.get("deployedActor"):
                    spellaction=True
                    poison="poison" in s.spells.get(name,{}).get("damageInflict",[])
                    if poison and "Toxicology" in options:e=dict(e,flat=e.get("flat",0)+s.mod);changed=True
                    if e["kind"]=="save" and "Critical Condition" in options:e=dict(e,extCriticalCondition=True);changed=True
                    if "Caustic Formulae" in options and charges and not used:
                        face=max(slots,default=0);bonus=dice(2+2*face,4)
                        if e["kind"]=="attack":e=rider(e,"Caustic Formulae",bonus,crit=False)
                        elif e["kind"] in ("save","auto"):e=dict(e,extCaustic=2+2*face)
                        charges-=1;used=changed=True
                tt.append(e)
            if spellaction and not area and "Interdisciplinary Practice" in options and weapon and not any(e.get("actionEconomy")=="bonus" for e in tt):
                tt.append(dict(weapon,count=1,actionEconomy="bonus"));changed=True
            seq.append(tt)
        if changed:out.append(r.variant(name="Esoteric Theories／"+r.name,turns=seq,
                   ledger=r.ledger+" 固定理论："+", ".join(options)+"。酸蚀另付一个实际剩余药剂师位。"))
    return out
