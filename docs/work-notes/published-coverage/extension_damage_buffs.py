"""Actual self-cast and item-activated schedules; setup and ongoing concentration are paid once."""
from dataclasses import replace
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import Access,Route,dice,targets
from extension_damage_contracts import owner_hit
from extension_damage_weapons import attack_event


def schedules(s,lane,routes):
    if lane.endswith("aoe"):return []
    near=lane.startswith("close");sus=lane.endswith("sustained");rounds=3 if sus else 1
    w=attack_event(s,near);out=[]
    src=[r for r in routes if not r.deploy and not r.access.gear and not r.access.allies and not r.portable_area and
         r.loadout in ("弓","单手盾","徒手","职业特性") and not any(e.get("pet") or e.get("castSpell") for t in r.turns for e in t)]
    # Keep distinct weapon identities/physical movement gates and both funding
    # budgets. This is the same pre-screen convention as official equipment.
    by={}
    for r in src:
        for dist in ((0,60) if not near else (0,)):
            if r.reach<dist:continue
            key=(r.access,r.loadout,dist,bool(r.conc));a=engine.rough(r,targets()[s.lv,lane])
            if key not in by or a>by[key][0]:by[key]=(a,r)
    src=[r for i,r in enumerate([v[1] for v in by.values()]) if r not in [x[1] for x in list(by.values())[:i]]]
    if not src:return []
    for name,minimum,bonus,conc,reach in (("Hunter's Mark",1,True,True,90),("Hex",1,True,True,90),
            ("Divine Favor",1,True,False,5000),("Spirit Shroud",3,True,True,10),("Holy Weapon",5,True,True,5000),
            ("Haste",3,False,True,5000),("Conjure Minor Elementals",4,False,True,15)):
        if name not in s.known or reach<=15 and not near:continue
        for spend in (0,1):
            pool=s.budget(sus or not spend)
            if not pool or pool[0]<minimum:continue
            rank=pool[0] if name in ("Conjure Minor Elementals","Spirit Shroud") else min(r for r in pool if r>=minimum)
            d=(dice(rank-2,8) if name=="Conjure Minor Elementals" else dice(1+(rank-3)//2,8) if name=="Spirit Shroud"
               else dice(2,8) if name=="Holy Weapon" else dice(1,4 if name=="Divine Favor" else 6))
            for r in src:
                if r.conc and conc:continue
                for warned in ((False,True) if not bonus and not sus else (False,)):
                    seq=[]
                    for i,t in enumerate(r.turns):
                        if not i and not warned and not bonus:seq.append([]);continue
                        tr=[]
                        for e in t:
                            if not i and bonus and e.get("actionEconomy")=="bonus":continue
                            if owner_hit(e) and name!="Haste" and (name not in ("Holy Weapon","Divine Favor") or e.get("weapon")):
                                e=dict(e,dice=e.get("dice",[])+d)
                            tr.append(e)
                        if name=="Haste" and w:
                            tr.append(dict(w[2],count=1,actionEconomy="haste"))
                        seq.append(tr)
                    if not any(seq):continue
                    out.append(r.variant(name=name+"／"+r.name+("（预警）" if warned else "（冷启）"),reach=min(r.reach,reach),turns=seq,
                        conc=r.conc or conc,access=replace(r.access,spend=max(r.access.spend,spend),special=max(r.access.special,int(warned))),
                        ledger=r.ledger+f" {rank}环，启动占实际动作或附赠，后续每击区分实物、距离和专注。"))
    return out


def spells_on_pet(s,lane):
    if s.cls!="Tamer" or s.lv<2:return []
    from source_actions_companions import companion_choice,spell_shelf
    from extension_damage_spells import official_spells
    n,src=companion_choice(s.lv,s.person.mode)
    additional=set(spell_shelf(n,src,s.lv))-s.known
    if not additional:return []
    out=[]
    for r in official_spells(s,lane,additional):
        if not any(e.get("castSpell") in additional for t in r.turns for e in t):continue
        out.append(r.variant(name=n+"在场／"+r.name,deploy="ext_pet",ledger=r.ledger+" 实体同伴在100尺内且持容器，拥有者支付自己的位与施法动作。"))
    return out
