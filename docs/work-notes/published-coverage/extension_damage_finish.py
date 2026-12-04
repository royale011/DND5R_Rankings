"""Physical source clarifications from the Splicer, disease and Kindred feature tables."""
from dataclasses import replace
from functools import cache
from dpr.resource_matrix.model import Access,attack,auto,dice,save,targets
from dpr.resource_matrix.drops import target_after_owner
from extension_damage_features import row
from extension_damage_spells import fallback
from extension_damage_weapons import attack_event
from extension_damage_contracts import owner_hit


@cache
def affected(key,lv):
    from extension_damage_sources import subjects
    s=subjects()[key]
    if s.cls=="Kindred":return lv>=1
    if s.cls=="Tamer":return s.name=="Splicer" and any(n<=lv and f["name"]=="Modular Upgrades I" for n,f in s.features)
    if s.cls=="Apothecary":
        from characters import cards
        return any("Infect" in (set(c.sheet_data[0])|set(c.sheet_data[1])|set(c.sheet_data[2])) for _,c in cards(key,lv))
    return False


def routes(s,lane,prior):
    if not affected(s.key,s.lv):return prior
    near=lane.startswith("close");area=lane.endswith("aoe");sustain=lane.endswith("sustained")
    rounds=3 if sustain else 1;tar=targets()[s.lv,lane];cnt=tar["count"];out=[]
    main=attack_event(s,near);backup,_=fallback(s,lane)
    if s.cls=="Kindred" and s.has("The Beast"):
        if main and not area:
            _,reach,hit=main;hits=2 if s.has("Bestial Fury") else 1
            from dpr.resource_matrix.drops import match_cr
            from parity_profiles import profile
            targets0=match_cr(tar["cr"])
            def eligible(m):
                kind=m["type"];kind=kind["type"] if isinstance(kind,dict) else kind
                return all(v in ("T","S","M","L") for v in m["size"]) and kind in ("aberration","beast","dragon","fey","fiend","giant","monstrosity","humanoid")
            hunger=dict(stock=s.data["blood"],cost=s.pb if s.has("Brujah Bane") else 1,
                       control=max(1,s.stat("wis")) if "Self-Control" in profile(s.person).get("feats",()) else 0,
                       dc=8+s.pb+s.stat("str"),eligible=sum(eligible(m) for m in targets0)/len(targets0),
                       near=near,pool=dice(*s.data["feed"]),flat=s.stat("con"))
            body=dict(hit,count=hits,edge=True,extHunger=hunger)
            out.append(row("The Beast／本回合所有D20",[[body] if i<s.pb else [hit] for i in range(rounds)],reach,
                     note="每轮一次附赠与一份短休使用次数，持续至下一个本人回合开始；原文标签显示D20 Tests为复数。"))
            keep=[]
            for r in prior:
                if "Bestial Flurry" in r.name or "Puissant Might／Beast" in r.name:
                    seq=[]
                    for i,tr in enumerate(r.turns):
                        turn=[]
                        for e in tr:
                            if owner_hit(e) and (i or "Feral Weapons" not in r.name):
                                e=dict(e,edge=True,extHunger=hunger)
                                if "Feral Weapons" in r.name and s.has("Feral Spirit") and len(e.get("dice",()))>1:
                                    e=dict(e,dice=e["dice"][:-1])
                            turn.append(e)
                        seq.append(turn)
                    out.append(r.variant(name="持续至下回合／"+r.name,turns=seq))
                else:keep.append(r)
            prior=keep
            if near and s.has("Bestial Fury"):
                # Blank swings need two Beast uses on a real hit. The form
                # consumes one additional use before its turn's attack action.
                for spends in (False,True):
                    reserved=min(s.pb,rounds) if spends else 0;uses=(s.pb-reserved)//2
                    if not uses:continue
                    offense=body if spends else dict(hit,count=s.person.attacks)
                    out.append(row("Bestial Fury／"+("已开Beast" if spends else "保留使用次数"),
                           [[dict(offense,extBeastChoice=uses)] for _ in range(rounds)],reach,1,
                           note="每回合首次实际命中后，花两次The Beast，只将武器本骰再掷一组择高。"))
    if s.cls=="Tamer" and s.has("Modular Upgrades I") and not lane.endswith("burst"):
        mode=s.person.mode
        name,reach,ev={"作战":("Sirenshriek",15,save(dice(3,8),s.dc,"int",targets=cnt)),
                      "侦察":("Phosphoburst",10,save(dice(2,10),s.dc,"con",targets=cnt)),
                      "支援":("Poison Web",20,save(dice(2,4),s.dc,"dex",targets=cnt,half=False,extPoisonWeb=True))}[mode]
        if (reach<=15)==near:
            charges=2 if s.has("Modular Upgrades II") else 1
            for warm in (False,True):
                seq=[]
                for i in range(rounds):
                    e=dict(ev,pet=True,deployedActor=True,classCompanion=True)
                    use=i==0 or (charges>1 and name!="Poison Web" and i<charges)
                    turn=[e] if use else []
                    if name=="Poison Web" and i:
                        turn.append(auto(dice(2,4),targets=cnt,pet=True,deployedActor=True,classCompanion=True,extPoisonTick=True,
                                         dc=s.dc,stat="str"))
                    if not area and (warm or i):turn.insert(0,backup)
                    seq.append(turn)
                out.append(row("Modular Upgrades／"+name+("（已在场）" if warm else "（冷启动）"),seq,reach,
                              deploy="ext_pet" if warm else "",kit="附赠范围" if warm and area else "驯兽同伴",
                              note="一只真实同伴每长休择一个模块、每休使用一次或两次。主人用附赠下令；冷启另付主动作召出。"))
    if s.cls=="Apothecary" and "Infect" in s.known:
        # The spell has no on-cast HP effect; never credit a putative
        # immediate packet to a one-turn kill. All damage ticks before an
        # affected enemy's own roll count under the sustained encounter window.
        prior=[r for r in prior if not any(e.get("castSpell")=="Infect" for tr in r.turns for e in tr)]
        if not area and sustain and s.pool:
            pattack=attack_event(s,near)
            if not near or s.has("Mutant Strain"):
                src=s.spells["Infect"];duration=any(x.get("concentration") for x in src.get("duration",()))
                rank=max(s.budget(True),default=0)
                if rank:
                    n=1+(rank-1)//2
                    fail=save(dice(n,12),s.dc,"con",castSpell="Infect",offTurn=True)
                    # The third **successful** save ends the spell after its
                    # third tick. There are only three enemy turns in this case.
                    one=target_after_owner(s.lv,lane)
                    modes=s.person.mode;vulnerable=s.lv>=15 and s.has("Mutant Strain") and modes in ("压制","远征")
                    weapon=pattack[2] if pattack else backup
                    weapon=dict(weapon,count=s.person.attacks,damageMultiplier=2 if vulnerable else 1)
                    if vulnerable:
                        from extension_damage_conditions import theories
                        chosen=theories(s.lv,modes)
                        if "Anatomical Precision" in chosen:weapon=dict(weapon,bonus=s.pb+s.mod,flat=s.mod)
                        if "Surgical Strikes" in chosen:weapon=dict(weapon,count=2)
                        if "Venomous Instruments" in chosen:weapon=dict(weapon,extSeparatePoison=s.mod)
                    after=[weapon] if near or not vulnerable and not backup.get("castSpell") else [weapon if vulnerable else backup]
                    seq=[[fail],[*after,fail],[*after,dict(fail,triggerChance=one)]]
                    if vulnerable and "Interdisciplinary Practice" in chosen:
                        seq[0].insert(0,dict(weapon,count=1,actionEconomy="bonus"))
                    out.append(row("Infect／"+("Dystrophy物理易伤" if vulnerable else "实际敌方回合"),seq,
                                min(60,pattack[1]) if pattack else 60,1,conc=duration,
                                note="本人主动作在60尺致病，伤害从目标回合开始。单目标，只有物理伤害受Dystrophy加倍。"))
        if s.has("Mutant Strain") and s.lv>=15 and s.person.mode in ("压制","远征") and main and not area:
            # No second PC's whole damage; an opening ally shot receives
            # only its damage increment from this vulnerable creature.
            from extension_damage_tactics import allied_weapon
            if sustain:
                grant=dict(allied_weapon(s,near),offTurn=True,extDystrophyIncrement=True)
                tick=save(dice(1,12),s.dc,"con",castSpell="Infect",offTurn=True)
                e=dict(main[2],count=s.person.attacks,damageMultiplier=2)
                seq=[[grant,tick],[e,grant,tick],[e,grant,dict(tick,triggerChance=target_after_owner(s.lv,lane))]]
                out.append(row("Dystrophy／盟友实击的额外部分",seq,main[1],access=Access(1,allies=1),
                       note="一名持相应物理武器的同级队友每轮一次匹配攻击；只加易伤多出的一份。"))
    return [*prior,*out]
