"""Fixed banner purchases from an existing rarity slot, attunement slots and hands."""
from __future__ import annotations
from collections import Counter
from dataclasses import dataclass
from functools import cache
from pathlib import Path
import json
try:
    from library import catalogue
    from characters import PRIMARY
    from books import optional_shelves
    from gear import attunement,item,occupied,package
    from warlord_pack import BOOK
except (ModuleNotFoundError,FileNotFoundError):
    # The portable vector release retains the same precommitted Warlord stock
    # without requiring installations of the historical review programs.
    from strength.function.banner_inventory import PRIMARY,BOOK,attunement,item,occupied,package
    catalogue=None


RARITY={"command":"uncommon","dauntless":"uncommon","life":"rare","everlasting":"very rare"}
PRINT={"command":"Banner of Command","dauntless":"Dauntless Standard","life":"Banner of Life","everlasting":"Everlasting Banner"}
# Fixed preferences picked before the mission and before the availability draw.
POLICIES=(((),.5),(("command",),.125),(("dauntless",),.125),(("life",),.125),
          (("everlasting",),.0625),(("pair",),.0625))
PAIR=(("life","everlasting"),("command","life"),("dauntless","life"),
      ("command","everlasting"),("dauntless","everlasting"),("command","dauntless"))
# A spare non-attuned utility is preferred to losing the package's protector
# or teleporter. A full attunement budget can force a different real exchange.
DISPLACE=("gloves","jug","soft","stones","cloak","bangle","cape","ring","helm","cube","crystal")
LINKED=" [关联出版物]"


@dataclass(frozen=True)
class BannerChoice:
    flags:tuple[str,...]
    weight:float
    displaced:tuple[str,...]
    attunements:int
    hands:int
    weapon_mode:str


@cache
def allowed(identity,related=False):
    key=identity.removesuffix(LINKED)
    if catalogue is None:
        path=Path(__file__).with_name("warlord_rules.json")
        return key in json.loads(path.read_bytes())["levels"]
    who=catalogue()[0].get(key)
    return bool(who and who.cls=="Warlord" and BOOK in optional_shelves(who,related or identity.endswith(LINKED)))


@cache
def _spend(level,holding,flags):
    items=tuple(sorted(holding,key=lambda k:(DISPLACE.index(k) if k in DISPLACE else 999,k)))
    choices=[tuple(k for k in items if item(k)["rarity"]==RARITY[f]) for f in flags]
    if any(not c for c in choices):return None
    from itertools import product
    for drops in product(*choices):
        if len(set(drops))!=len(drops):continue
        count=occupied(set(holding)-set(drops))+len(flags)
        if count<=attunement("Warlord",level):return drops,count
    return None


def _tier(level):
    return 1+(level>=5)+(level>=11)+(level>=17)


@cache
def _choices(identity,level,stock,related,weapon_kit,holding,excluded):
    none=((),(),occupied(holding),0,"ordinary")
    if not allowed(identity,related) or not holding:return (BannerChoice((),1.,(),none[2],0,"ordinary"),)
    aggregate=Counter()
    for pref,prob in POLICIES:
        candidates=PAIR if pref==("pair",) else (pref,)
        acquired=None
        for flags in candidates:
            if not flags:break
            if excluded.intersection(flags):continue
            paid=_spend(level,holding,flags)
            if paid is not None:
                acquired=(flags,*paid)
                break
        if acquired is None:
            aggregate[none]+=prob
            continue
        flags,drops,att=acquired
        if len(flags)==2:
            modes=(("two-flags",1.),)
        elif weapon_kit=="shield":
            modes=(("flag-shield",.5),("flag-weapon",.5))
        else:modes=(("flag-weapon",1.),)
        for mode,part in modes:
            aggregate[flags,drops,att,len(flags),mode]+=prob*part
    if abs(sum(aggregate.values())-1)>1e-12:raise ValueError(("banner allocation",identity,level,stock))
    return tuple(BannerChoice(flags,p,drop,att,hands,mode)
                 for (flags,drop,att,hands,mode),p in aggregate.items())


def choices(identity,level,kit,*,related=False,weapon_kit="ranged",inventory=None,excluded=()):
    """Functional stock 0–3 or its existing PRIMARY label; all weights are conditional on that stock."""
    if not 1<=level<=20 or weapon_kit not in ("ranged","shield"):raise ValueError((level,weapon_kit))
    stock=PRIMARY[kit] if isinstance(kit,int) and 0<=kit<4 else kit
    if stock not in PRIMARY:raise ValueError(stock)
    owned=package("Warlord",level,stock) if inventory is None else inventory
    banned=frozenset(excluded)
    if not banned<=RARITY.keys():raise ValueError(("unknown banner",sorted(banned-RARITY.keys())))
    return _choices(identity,level,stock,bool(related),weapon_kit,frozenset(owned),banned)


def dpr_choices(identity,level,gear,*,related=False,weapon_kit="ranged",inventory=None,excluded=()):
    """Conditional on the existing DPR gear state. The DPR lattice pays its own acquisition probability once."""
    if gear not in (0,1,2):raise ValueError(gear)
    if not gear:return (BannerChoice((),1.,(),0,0,"ordinary"),)
    if inventory is not None:
        return choices(identity,level,PRIMARY[1],related=related,weapon_kit=weapon_kit,inventory=inventory,excluded=excluded)
    sums=Counter()
    for stock in PRIMARY[1:]:
        for s in choices(identity,level,stock,related=related,weapon_kit=weapon_kit,excluded=excluded):
            sums[s.flags,s.displaced,s.attunements,s.hands,s.weapon_mode]+=s.weight/3
    return tuple(BannerChoice(f,p,d,a,h,m) for (f,d,a,h,m),p in sums.items())


def apply_raw(profile,choice):
    """Apply the paid inventory and printed hand state to a frozen functional actor."""
    import copy
    if not choice.flags:return profile
    r=copy.deepcopy(profile);p=r.get("publication") or {}
    kit=p.get("warlordPack",{}).get("kit","ranged")
    if r.get("cls")!="Warlord" or not set(choice.displaced)<=set(r["gear"]):
        raise ValueError("a banner must exchange an actually held item on a Warlord")
    r["gear"]=[x for x in r["gear"] if x not in choice.displaced]
    guard=sum(x in ("cloak","ring") for x in choice.displaced)
    r["ac"]-=guard;r["save"]=[v-guard for v in r["save"]]
    if "gloves" in choice.displaced:r["skills"][2]-=5
    if kit=="shield" and choice.weapon_mode!="flag-shield":r["ac"]-=2
    orig=p["weapon"];p["bannerChoice"]={"flags":list(choice.flags),"weapon_mode":choice.weapon_mode,
            "displaced":list(choice.displaced),"attunements":choice.attunements,"hands":choice.hands}
    if choice.weapon_mode in ("flag-shield","two-flags"):
        p.pop("warlordLightWeapon",None)
        p["weapon"]=[dict(orig[0],name="No ranged weapon",range=0,longRange=0),
                     {"name":"Unarmed Strike","range":5,"longRange":5,"hit":r["pb"]+r["stat"][0],
                      "dice":0,"die":1,"flat":max(0,1+r["stat"][0]),"edge":0,"crit":20,"type":"bludgeoning","bannerUnarmed":True}]
    else:
        p["weapon"][0]={"name":"Dagger","range":20,"longRange":60,"hit":r["pb"]+r["stat"][1],
                        "dice":1,"die":4,"flat":r["stat"][1]+(2 if p.get("warlordPack",{}).get("style")=="Dueling" else 0),
                        "edge":0,"crit":20,"type":"piercing","thrown":True}
    r["publication"]=p
    return r
