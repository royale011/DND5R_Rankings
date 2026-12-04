"""Planning identities of ordinary weapons; keep hands and damage dice separately."""
from ..model import proficiency

KITS=("长柄/重武器","双持","投掷","弓","弩","奥法武器","单手盾")


def identify_weapon_objects(cls,level,lane,routes):
    if cls not in ("Paladin","Barbarian","Fighter","Ranger"):return routes
    close=lane.startswith("close")
    result=[]
    for r in routes:
        kit=r.loadout.split("·",1)[0]
        if kit not in KITS:
            result.append(r);continue
        turns=[]
        for i,tr in enumerate(r.turns):
            row=[]
            for j,e in enumerate(tr):
                if e.get("weapon") not in ("main","off") or not e.get("dice"):
                    row.append(e);continue
                hand=e["weapon"];light=e.get("lightAttack")
                nd,ds=e["dice"][0][:2]
                natural_type=e.get("weaponType")
                throw=False
                if kit=="双持":
                    throw=not close
                    if throw:
                        typ="dagger" if ds==4 or "双匕" in r.name else "handaxe"
                    elif hand=="main":typ="shortsword"
                    elif nd==1 and ds==8:typ="rapier"
                    elif light=="nick" or e.get("weaponObject")=="nick" or not e.get("mastery"):typ="scimitar"
                    else:typ="shortsword"
                    obj=("main" if hand=="main" else "nick" if typ=="scimitar" else
                         "rapier" if typ=="rapier" else "second_shortsword")
                elif kit in ("弓","弩") or (kit=="奥法武器" and not close):
                    typ="heavy crossbow" if ds==10 else "shortbow" if ds==6 else "longbow"
                    obj="main"
                elif kit=="单手盾" or kit=="投掷":
                    throw=not close
                    typ="javelin" if throw else "longsword";obj="main"
                else:
                    typ="greatsword" if "巨剑" in r.name or (nd,ds)==(2,6) else "glaive"
                    obj="main"
                typ=natural_type or typ
                ability=("dex" if typ in ("longbow","heavy crossbow","shortbow","light crossbow")
                         or kit=="双持" and (e.get("elf") or cls=="Ranger" and close) else "str")
                if not close and e.get("cantrip"):ability="int"
                archery=2 if typ in ("longbow","heavy crossbow","shortbow","light crossbow") and (cls=="Fighter" or cls=="Ranger" and level>=2) else 0
                if "weaponAbilityMod" in e:mod=e["weaponAbilityMod"]
                else:mod=e["bonus"]-proficiency(level)-archery
                token=e.get("weaponObject",f"throw:{i+1}:{j+1}" if throw else obj)
                q=dict(e,weaponType=typ,weaponObject=token,attackAbility=e.get("attackAbility",ability),
                       weaponAbilityMod=mod,usesAbilityDamage=e.get("usesAbilityDamage",True))
                # Paladins learn only two masteries. The light pair already uses
                # shortsword Vex and scimitar Nick; a third rapier has its die, not Vex.
                if cls in ("Paladin","Ranger") and close and typ=="rapier":q["mastery"]=""
                row.append(q)
            turns.append(row)
        result.append(r.variant(turns=turns))
    return result
