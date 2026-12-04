"""Apply a magic item to one identified physical weapon on a fixed martial sheet."""
from dataclasses import dataclass, replace
from itertools import permutations

from .model import dice,save,tier


@dataclass(frozen=True)
class WeaponItem:
    name: str
    bonus: int
    extra_d6: int=0
    on_twenty: int=0
    vorpal: bool=False


ASCENDANT=WeaponItem("升华龙怒",3,3,5)
VORPAL=WeaponItem("斩首",3,0,30,True)
ONE_ITEM=(WeaponItem("+1",1),WeaponItem("+2",2),WeaponItem("觉醒龙怒",2,2,5),ASCENDANT)
SWORDS={"glaive","greatsword","longsword","scimitar"}
LIGHT_ALTERNATIVES={"shortsword","rapier"}
THROWN={"handaxe","dagger","javelin","spear","trident","light hammer","lighthammer","dart"}
AUDITED={"Fighter","EldritchKnight","Barbarian","Paladin","Ranger"}


def owned(e):
    return (e.get("kind")=="attack" and e.get("weapon") in ("main","off")
            and not any(e.get(k) for k in ("pet","deployedActor","classCompanion","simulacrumActor","selfForm","ownerForm")))


def identify(route,near):
    """One nonreturning thrown object cannot fly on every subsequent attack."""
    turns=[];objects={};projectiles=set()
    for i,row in enumerate(route.turns,1):
        current=[]
        for j,e in enumerate(row,1):
            obj=e.get("weaponObject");typ=e.get("weaponType")
            if not owned(e) or not obj or not typ:
                current.append(e);continue
            flying=(not near and not e.get("returningWeapon") and
                    (str(obj).startswith("throw:") or typ in THROWN))
            if not flying:
                objects.setdefault(obj,typ);current.append(e);continue
            # A throw:n:j ID is assigned by the fixed sheet. For a counted
            # event, split it into separate, actual projectiles at the boundary.
            for x in range(e.get("count",1)):
                identity=(obj if str(obj).startswith("throw:") and e.get("count",1)==1 else f"throw:{i}:{j}:{x+1}")
                shot=dict(e,count=1,weaponObject=identity)
                current.append(shot);objects.setdefault(identity,typ);projectiles.add(identity)
        turns.append(current)
    return turns,objects,projectiles


def item_targets(turns,objects,projectiles):
    result=[]
    thrown_roles=set()
    for row in turns:
        for e in row:
            obj=e.get("weaponObject")
            if obj not in objects or obj in result:continue
            if obj in projectiles:
                # Choose one projectile of each hand/type from the opening kit.
                # Later cheap copies remain mundane rather than creating more slots.
                role=(e.get("weapon"),objects[obj])
                if role in thrown_roles:continue
                thrown_roles.add(role)
            result.append(obj)
    return result


def is_vorpal_type(typ,near):
    return typ in SWORDS or near and typ in LIGHT_ALTERNATIVES


def item_name(items):
    names={"main":"主武器","nick":"迅击副武器","rapier":"另换刺剑","off_vex":"另换轻武器"}
    return "＋".join(v.name+"["+names.get(k,k)+"]" for k,v in items.items())


def extra_dice(e,add):
    if not add:return e
    event=dict(e,dice=e["dice"]+add)
    if e.get("hewDice"):event["hewDice"]=e["hewDice"]+add
    return event


def enchant(e,items,tattoo):
    if not owned(e):return e
    prop=items.get(e.get("weaponObject"))
    if not prop:return dict(e,tattoo=True) if tattoo else e
    result=extra_dice(e,dice(prop.extra_d6,6))
    result=dict(result,bonus=result["bonus"]+prop.bonus,flat=result.get("flat",0)+prop.bonus,
                nat=prop.on_twenty,vorpal=prop.vorpal)
    if tattoo:result["tattoo"]=True
    if prop.vorpal and e["weaponType"] not in SWORDS:
        # A legal alternative scimitar has the Light/Nick base and no Vex.
        # Even a bonus attack that formerly drew a d8 rapier now rolls a d6.
        result["weaponType"]="scimitar"
        if result.get("mastery")=="vex":result.pop("mastery")
        for key in ("dice","hewDice"):
            if result.get(key):
                first,*riders=result[key]
                result[key]=[[first[0],6,*first[2:]],*riders]
    return result


def enlarge(e):
    if not owned(e) or not e.get("weaponType") or not e.get("dice"):return e
    # Triple the enlarged weapon's own normal dice, including both dice of a
    # greatsword. The remainder are separate class, feat, spell or item riders.
    result=dict(e)
    for k in ("dice","hewDice"):
        if not e.get(k):continue
        first,*rest=e[k]
        result[k]=[[3*first[0],*first[1:]],*rest]
    if e.get("attackAbility")=="str" and "weaponAbilityMod" in e:
        increase=max(0,7-e["weaponAbilityMod"])
        result["weaponAbilityMod"]=e["weaponAbilityMod"]+increase
        result["bonus"]=e["bonus"]+increase
        if e.get("usesAbilityDamage") is True:result["flat"]=e.get("flat",0)+increase
        if e.get("graze"):result["graze"]=e["graze"]+increase
    return result


def single_action(row,num):
    """Pay the ordinary Magic action; retain just one surged Attack action.

    Nick is part of that action and costs no ordinary swing. A legal BA already
    present in this particular itinerary remains limited to one; alternatives
    gated by a crit or the Spirit Guardian's d20 stay conditional.
    """
    faces={e.get("tableFace") for e in row if e.get("tableKey")=="圣武士两战资源"}
    if faces:
        result=[]
        for face in sorted(faces):
            selected=[e for e in row if not e.get("tableKey") or
                      (e.get("tableKey")=="圣武士两战资源" and e.get("tableFace")==face)]
            clean=[{k:v for k,v in e.items() if k not in ("tableFace","tableKey","tableSides")} for e in selected]
            sides=next(e["tableSides"] for e in selected if e.get("tableKey")=="圣武士两战资源")
            result.extend(dict(e,tableKey="圣武士两战资源",tableFace=face,tableSides=sides)
                          for e in single_action(clean,num))
        return result
    out=[];left=num;nick=False;bonus=False
    for e in row:
        if not owned(e):continue
        if e.get("actionEconomy")=="reaction" or e.get("offTurn"):continue
        if e.get("spiritGate"):
            out.append(e);continue
        if e.get("actionEconomy")=="bonus" or e.get("whenCrit") or e.get("lightAttack")=="dual":
            if not bonus:out.append(e);bonus=True
            continue
        if e.get("lightAttack")=="nick":
            if not nick:out.append(dict(e,count=1) if e.get("count",1)>1 else e);nick=True
            continue
        if left<=0:continue
        count=min(left,e.get("count",1))
        out.append(dict(e,count=count) if count!=e.get("count",1) else e)
        left-=count
    return out


def physical_weapon_items(cls,level,lane,route):
    """None means the existing unmarked route generator remains authoritative."""
    if cls not in AUDITED or route.loadout in ("祝福武器","自制加速"):return None
    near=lane.startswith("close");area=lane.endswith("aoe");sus=lane.endswith("sustained")
    if not any(owned(e) and e.get("weaponObject") and e.get("weaponType") for t in route.turns for e in t):
        return None
    turns,objects,lost=identify(route,near)
    ids=item_targets(turns,objects,lost)
    result=[]
    def put(name,seq,gear,description,*,warning=0,concentration=None,spend=0):
        result.append(route.variant(name=route.name+"／"+name,turns=seq,access=replace(route.access,
                      gear=gear,special=max(route.access.special,warning),spend=max(route.access.spend,spend)),
                      ledger=route.ledger+" "+description,loadout=route.loadout+"·"+name,
                      conc=route.conc if concentration is None else concentration))
    def apply(items,tattoo):
        return [[enchant(e,items,tattoo) for e in row] for row in turns]
    for obj in ids:
        name=ONE_ITEM[tier(level)-1];items={obj:name}
        label=item_name(items)
        put(label,apply(items,False),1,"单件装备绑定实物："+label+"。非回返投掷后不会强化下一枚武器。")
    kits=[{obj:ASCENDANT} for obj in ids]+[{obj:VORPAL} for obj in ids if is_vorpal_type(objects[obj],near)]
    if near and len(ids)>1:
        kits.extend({a:ASCENDANT,b:VORPAL} for a,b in permutations(ids,2) if is_vorpal_type(objects[b],True))
    for items in kits:
        label=item_name(items)
        swapped=[obj for obj,prop in items.items() if prop.vorpal and objects[obj] not in SWORDS]
        note="极限物件分别绑定实际武器："+label+"。"
        if swapped:note+=" "+"/".join(swapped)+"实际换为弯刀（d6、无Vex），不沿用短剑或刺剑精通。"
        ink=apply(items,True)
        kit=label+"＋血怒刺青"
        slots=len(items)+1
        put(kit,ink,2,note+f" {slots}个同调位，刺青最多10次实际武器命中。")
        if not near and not area and any(x in ("longbow","shortbow","heavycrossbow","lightcrossbow",
                                                "heavy crossbow","light crossbow","handcrossbow","hand crossbow") for x in objects.values()):
            slayer=[[dict(e,link=save(dice(6,10),17,"con")) if
                      owned(e) and e.get("weaponObject") in items and not e.get("link")
                      else e for e in tr] for tr in ink]
            if slayer!=ink:
                put(kit+"＋杀戮弹药",slayer,2,note+" 正确敌种的杀戮箭／矢，每轮只结算一次真实触发。",warning=1)
        if not area:
            put(kit+"＋巨化药水",[[enlarge(e) for e in row] for row in ink],2,
                note+" 巨化持续24小时，两手各自武器的本骰变三倍；只有使用力量的攻击才改力量。",warning=1)
        if not near or area or route.conc or cls=="Barbarian":continue
        # The plug-in itself occupies an attunement. Two named magic weapons
        # leave no slot for Blood Fury Tattoo; a one-weapon loadout still has one.
        use_ink=len(items)==1
        equipped=ink if use_ink else apply(items,False)
        infused=[[extra_dice(e,dice(6,8)) if e["kind"]=="attack" and not any(
                 e.get(k) for k in ("pet","deployedActor","simulacrumActor","classCompanion")) else e for e in row]
                 for row in equipped]
        for warned in (False,True):
            fighter=cls in ("Fighter","EldritchKnight")
            surge=fighter and level>=2 and (not sus or level>=17)
            if not warned and not sus and not surge:continue
            seq=infused if warned else [single_action(infused[0],1+sum(level>=n for n in (5,11,20))) if surge else [],*infused[1:]]
            text="八环微元素插件＋"+label+("＋血怒刺青" if use_ink else "")+("（预警）" if warned else "（冷启）")
            ledger=note+" 三同调，留出独立八环魔咒武器。"+("剩一位给刺青。" if use_ink else "两件武器均要同调，本组合没有刺青。")
            ledger+=("预警花施法动作，专注10分钟。" if warned else "首轮普通魔法动作施法；仅确有动作如潮者保留一次攻击动作，含合法的一次Nick和附赠。")
            put(text,seq,2,ledger,warning=int(warned),concentration=True,spend=int(surge and not warned))
            # A 24-hour potion may already be active when the ten-minute aura
            # must be started in combat; its warning requirement is independent.
            if any(seq):
                put(text+"＋巨化药水",[[enlarge(e) for e in tr] for tr in seq],2,
                    ledger+" 药水此前已饮用，三倍只作用于每件武器的本骰。",warning=1,concentration=True,
                    spend=int(surge and not warned))
    return result
