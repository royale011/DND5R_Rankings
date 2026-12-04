"""Book-qualified fantasy item/weapon rules, paid on the official equipment axis."""
from dataclasses import replace
import re
from dpr.resource_matrix.model import Access,Route,attack,dice,save,targets
from extension_damage_features import row
from extension_damage_contracts import owner_hit
from extension_damage_sources import shelves
from extension_damage_weapons import attack_event,tier_for_items,rider
from books import assets
from library import plain


def gun(s,lane):
    if s.cls!="Gunslinger":return []
    near=lane.startswith("close");area=lane.endswith("aoe");sus=lane.endswith("sustained");rounds=3 if sus else 1
    actual=assets("ValdaGunslinger","baseitem")
    # Two actual mastery selections per technology shelf, expanded only
    # when the progression grants an additional trained weapon.
    group=s.arm if s.arm in ("rifle","pistol","area") else "rifle"
    printed={"rifle":("Musket","Hunting Rifle","Assault Rifle"),"pistol":("Pistol","Revolver","Handgun"),
             "area":("Blunderbuss","Cannon","Double-Barrel Shotgun")}[group]
    out=[];count=targets()[s.lv,lane]["count"];dex=s.stat("dex");at=s.pb+dex+2
    for name in printed:
        item=actual.get(name)
        if not item:continue
        props=set(item.get("property",[]));flat=dex if "GC:VSS-F" not in props or s.lv>=11 else 0
        base,face=map(int,item["dmg1"].split("d"));pool=dice(base,face)
        if s.lv>=11 and "GC:VSS-F" not in props:pool+=dice(1,8)
        mastery=(item.get("mastery") or [""])[0].split("|")[0]
        rg=int(item["range"].split("/")[0]);long=int(item["range"].split("/")[-1])
        tech="ext_modern" if any("VSS-M" in p for p in props) else "ext_industrial" if any("VSS-I" in p for p in props) else ""
        if area:
            if mastery=="Explode" and not near:
                blast=save(dice(base,face),8+s.pb+dex,"dex",targets=count)
                out.append(row(name+"／Explode替换一击",[[blast]],rg,deploy=tech,kit="单击替换范围",
                               note="印刷精通以攻击动作的一击置换5尺半径的游戏效果，每回合一次；逐目标豁免，伤害不加正属性。"))
            continue
        if near and mastery!="Scatter" and not (s.subject.name=="Pistolero" and s.lv>=3):continue
        limit=1 if "LD|XPHB" in props else s.person.attacks
        normal=attack(pool,flat,at,count=limit,crit=17 if s.lv>=17 else 18 if s.lv>=9 else 19 if s.lv>=2 else 20,
                      weapon="main",weaponObject="main",weaponType=name.lower(),weaponAbilityMod=dex,attackAbility="dex",usesAbilityDamage=flat!=0,
                      actionEconomy="attack",weaponSheet="铳士/"+group)
        if mastery=="Vex":normal["mastery"]="vex"
        clip=item.get("reload",1000)
        for automatic in ((False,True) if mastery=="Automatic" else (False,)):
            n=limit*(2 if automatic else 1);e=dict(normal,count=n)
            if automatic:e.update(noAdv=True,disadv=True)
            seq=[];left=clip
            for _ in range(rounds):
                if left<n:left=clip  # printed reload spends the otherwise unused BA
                seq.append([dict(e,count=min(left,n))]);left-=min(left,n)
            if s.lv>=20:
                seq=[[dict(v,extHead=1) for v in t] for t in seq]
            actual_range=5 if near else rg
            suffix="" if near or rg>=60 else "［近投］"
            out.append(row(name+("／Automatic" if automatic else "")+suffix,seq,actual_range,deploy=tech,kit="弓",
                        note="按此书的武器骰、熟练与弹量、装载和换匣动作；已选的精通在同一生涯保留。"))
            if not near and rg<60<=long:
                far=[[dict(x,longThrowDisadv=mastery!="Sighted") for x in t] for t in seq]
                out.append(out[-1].variant(name=out[-1].name.replace("［近投］","［长投］"),reach=long,turns=far))
    return out


def options(s,lane,routes):
    near=lane.startswith("close");area=lane.endswith("aoe");out=[]
    books=set(shelves(s.subject,s.person.related));num=targets()[s.lv,lane]["count"]
    if s.cls=="Magus" and "Magus2024" in books:
        item=assets("Magus2024","item")["Miniature Multiverse Model"]
        for r in routes:
            if r.loadout!="施法" or r.access.gear:continue
            seq=[];changed=False
            for tr in r.turns:
                tt=[];reaction=True
                for e in tr:
                    if e.get("castSpell") in s.known and not e.get("pet"):
                        if e["kind"]=="attack":e=dict(e,bonus=e["bonus"]+1)
                        elif e["kind"]=="save":
                            e=dict(e,dc=e["dc"]+1)
                            if reaction:e["extFirstDisadv"]=True;reaction=False
                        changed=True
                    tt.append(e)
                seq.append(tt)
            if changed:out.append(r.variant(name="Miniature Multiverse Model／"+r.name,turns=seq,
                  access=replace(r.access,gear=1 if s.lv>=11 else 2),ledger=r.ledger+" 同调一件实际很珍稀法器，给自己法术DC/命中+1，60尺内用自己的反应影响一名目标一次D20。"))
        if near and area:
            out.append(row("Scythe of Grim Harvest／Sweeping Shear",[[save(dice(3,6),13,"dex",flat=s.lv,targets=num)]],10,
                    access=Access(gear=1 if s.lv>=5 else 2),kit="本职武器联动",
                    note="同书实际稀有武器的魔法动作，给付真实物品。任何人都能造成的完整独立范围伤害单列。",
                    portable_area=True))
    if s.cls=="Monster Hunter" and not near and not area:
        arrows=assets("GrimHollowPG24","item")
        for r in routes:
            if r.access.gear or r.deploy or not any(e.get("weaponType") in ("longbow","shortbow","heavy crossbow","light crossbow") for t in r.turns for e in t):continue
            for name,die in (("Arrow, Acid",6),("Arrow, Holy Water",8)):
                if name not in arrows:continue
                tr=[];left=2 if lane.endswith("sustained") else 1
                for t in r.turns:
                    paid=[]
                    for e in t:
                        if left and owner_hit(e):
                            pieces=min(left,e.get("count",1));left-=pieces
                            if name=="Arrow, Acid":hit=dict(e,dice=e["dice"]+dice(2,die),count=pieces)
                            else:
                                from extension_damage_weapons import opponent
                                hit=dict(e,extCreatureChance=opponent(s.lv,lane,("fiend","undead")),extCreatureDice=dice(2,die),count=pieces)
                            paid.append(hit)
                            if e.get("count",1)>pieces:paid.append(dict(e,count=e["count"]-pieces))
                        else:paid.append(e)
                    tr.append(paid)
                out.append(r.variant(name=name+"／"+r.name,turns=tr,reach=max(16,r.reach//2),
                    access=replace(r.access,gear=1,spend=1),ledger=r.ledger+" 花费实际炼金弹药，发射即耗、射程减半；附加物效果不再豁免。"))
    if s.cls=="Gunslinger" and not near and not area and "ValdaPlayerPack" in books:
        for r in routes:
            if r.access.gear or not any(e.get("weaponType") for t in r.turns for e in t):continue
            seq=[]
            for t in r.turns:
                new=[];used=False
                for e in t:
                    if e.get("actionEconomy")=="bonus":continue
                    if owner_hit(e) and not used:
                        used=True;new.append(dict(e,count=1,dice=dice(2,12),flat=s.stat("dex")))
                        if e.get("count",1)>1:new.append(dict(e,count=e["count"]-1))
                    else:new.append(e)
                seq.append(new)
            out.append(r.variant(name="Portable Cannonballs／"+r.name,turns=seq,access=replace(r.access,gear=1),
                ledger=r.ledger+" 此弹替换原本武器伤害，每轮只激活一枚，另付本人附赠。"))
    if s.cls=="Gunslinger" and not near and not area and "ValdaPlayerPack2" in books:
        charms=assets("ValdaPlayerPack2","item")
        for r in routes:
            if r.access.gear or r.conc or r.loadout!="弓" or not any(e.get("weaponObject")=="main" for tr in r.turns for e in tr):continue
            for tag,rarity in (("+1 Blade",1),("+2 Blade",2),("+3 Blade",3),("Lightning Bolt",2),("Die",1),("Quiver",1),("Flame",1)):
                name="Weapon Charms, "+tag
                if name not in charms or tag=="Flame" and not lane.endswith("sustained"):continue
                seq=[]
                for i,tr in enumerate(r.turns):
                    tt=[];changed=False
                    for e in tr:
                        if e.get("weaponObject")=="main" and owner_hit(e):
                            changed=True
                            if tag.startswith("+"):
                                n=int(tag[1]);e=dict(e,flat=e.get("flat",0)+n,bonus=e["bonus"]+n)
                            elif tag=="Lightning Bolt":e=dict(e,dice=e["dice"]+dice(1,6))
                            elif tag=="Die":e=dict(e,extCharmDie=True)
                            elif tag=="Quiver":
                                if not s.printed_weapons[False].get("loading"):changed=False
                                else:e=dict(e,count=max(e.get("count",1),s.person.attacks))
                            else:e=dict(e,extFlameCharm=True)
                        tt.append(e)
                    if not changed:break
                    if tag=="Flame":
                        from dpr.resource_matrix.model import auto
                        from dpr.resource_matrix.drops import target_after_owner
                        tt.append(auto([],0,extFlameTick=True,offTurn=True,triggerChance=target_after_owner(s.lv,lane) if i==2 else 1))
                    seq.append(tt)
                if len(seq)==len(r.turns):
                    out.append(r.variant(name=name+"／"+r.name,turns=seq,access=replace(r.access,gear=1 if tier_for_items(s.lv)>=rarity else 2),
                        ledger=r.ledger+" 此武器只附一枚符，重新同调并占一槽。等阶强化与武器本有加值择高。"))
    return out
