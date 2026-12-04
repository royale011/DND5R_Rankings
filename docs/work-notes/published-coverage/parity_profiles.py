"""Fixed, source-legal expansion careers. Selections are made before the encounter."""
from functools import cache
from casting_book import base_subject,raw_table,numeric
from library import load,catalogue

FOCUS=frozenset(("Blood Hunter","Illrigger","Pugilist","Psion"))
PSION_SOURCE="XUA2025PsionUpdate"
REMOVED_PSION_MODES=frozenset(("Attack Mode","Defense Mode"))
# Six names give the complete career. The table grants only 2/3/4/5/6 at the
# levels below. Everyone shares one discipline per turn, subject to its exceptions.
PSION={
    "控场":("Foresight",("Id Insinuation","Psionic Backlash","Expanded Awareness","Bolstering Precognition","Psionic Guards","Inerrant Aim")),
    "杀伤":("Psychic Scream",("Destructive Thoughts","Inerrant Aim","Sharpened Mind","Psionic Backlash","Biofeedback","Id Insinuation")),
    "救援":("Power Word Heal",("Bolstering Precognition","Devilish Tongue","Psionic Backlash","Biofeedback","Expanded Awareness","Psionic Guards")),
    "调研":("Power Word Kill",("Expanded Awareness","Observant Mind","Devilish Tongue","Id Insinuation","Psionic Backlash","Bolstering Precognition")),
    "变形":("Shapechange",("Biofeedback","Psionic Backlash","Sharpened Mind","Inerrant Aim","Destructive Thoughts","Observant Mind")),
}
BH_CURSES={
    "弓":("Blood Curse of the Eyeless","Blood Curse of the Marked","Blood Curse of Binding","Blood Curse of Exposure","Blood Curse of the Muddled Mind"),
    "剑盾":("Blood Curse of Binding","Blood Curse of the Marked","Blood Curse of the Eyeless","Blood Curse of Exposure","Blood Curse of the Anxious"),
}
ILL_BOONS={
    "":("Soul Eater","Conflagrant Channel","Dis's Onslaught (Passive)","Hellsight"),
    "Architect of Ruin":("Bedevil","Conflagrant Channel","Dis's Onslaught (Passive)","Hellsight"),
    "Painkiller":("Soul Eater","Unleash Hell","Dis's Onslaught (Passive)","Hellish Frenzy"),
    "Hellspeaker":("Bedevil","Conflagrant Channel","Hellsight","Dis's Onslaught (Passive)"),
    "Sanguine Knight":("Abating Seal","Conflagrant Channel","Dis's Onslaught (Passive)","Soul Eater"),
    "Shadowmaster":("Bedevil","Conflagrant Channel","Hellish Frenzy","Hellsight"),
}
PUG_WEAPONS={
    "Mugfist Knuckles":("bludgeoning","goldOnCrit",1),
    "Penitent Pummelers":("bludgeoning","fiendUndeadRadiant",1),
    "Mage Mashers":("bludgeoning","casterForce",2),
    "Ferguson's Talons":("slashing","nineLives",2),
    "Ramuh's Katar":("piercing","lightningCrit",2),
    "Yggdrasil's Tap":("piercing","hitDieDrain",1),
    "Bonebreakers":("bludgeoning","maim",3),
    "Ratbite":("slashing","necroticCrit",3),
}

def modes(s):
    if s.cls=="Psion":return tuple(PSION)
    if s.cls=="Blood Hunter":return tuple(stat+"/"+route for stat in ("int","wis") for route in BH_CURSES)
    if s.cls=="Illrigger":return ("魔刃","守阵")
    if s.cls=="Pugilist":return ("徒手守位","拳套进攻","犬伴进攻") if s.name=="Dog and Hound" else ("徒手守位","拳套进攻")
    return ()

def weight(s,mode):
    if s.cls=="Blood Hunter":
        # Two equally plausible Hemocraft abilities. Lycan spends more of its
        # encounter in a melee form; the other preselected careers favour the bow.
        bow=.35 if s.name=="Order of the Lycan" else .65
        return (bow if is_archer(mode) else 1-bow)/2
    if s.cls=="Illrigger":
        charisma=.70 if s.name in ("Architect of Ruin","Hellspeaker") else .50
        return charisma if mode=="魔刃" else 1-charisma
    if s.cls=="Psion":return 1/len(PSION)
    if s.cls=="Pugilist":return 1/3 if s.name=="Dog and Hound" else .5
    return None

def is_archer(mode):return not mode.endswith("剑盾")
def ninth(mode):return PSION.get(mode,PSION["救援"])[0]

@cache
def optional(cls):
    base=base_subject(cls)
    return {r["name"]:r for r in load(base.path).get("optionalfeature",[])}

@cache
def printed_choices(cls,lv,subclass,chosen):
    by=optional(cls)
    for name in chosen:
        src=by[name]
        prereq=src.get("prerequisite",[])
        for rule in prereq:
            level=rule.get("level",{})
            if not isinstance(level,dict):continue
            if level.get("level",0)>lv:raise ValueError((cls,lv,name))
            if level.get("subclass",{}).get("name",subclass)!=subclass:raise ValueError((cls,subclass,name))
    if len(set(chosen))!=len(chosen):raise ValueError(("Repeated paid choice",cls,chosen))
    return chosen


@cache
def granted_boons(subclass,level):
    """The relevant contract gives three extra named boons outside the paid count."""
    if not subclass:return ()
    found=[]
    for name,record in optional("Illrigger").items():
        if any(isinstance((r:=p.get("level")),dict) and r.get("subclass",{}).get("name")==subclass and
               r.get("level",0)<=level for p in record.get("prerequisite",[])):
            found.append(name)
    return tuple(found)

def profile(c):
    s=getattr(c,"source",None);sub=s.name if s and not s.base else "";mode=getattr(c,"mode","")
    if c.cls not in FOCUS:
        from parity_careers import career
        return career(c.cls,c.lv,sub,mode)
    return build(c.cls,c.lv,mode,sub)

@cache
def build(cls,l,mode,subclass=""):
    if cls not in FOCUS:return {}
    if cls=="Blood Hunter":
        bow=is_archer(mode);table=BH_CURSES["弓" if bow else "剑盾"]
        s=base_subject(cls)
        count=numeric(raw_table(s,l,"Blood Curses Known"))
        if not count:count=1+sum(l>=v for v in (6,10,14,18))
        curses=list(printed_choices(cls,l,subclass,table[:count]))
        free={"Order of the Ghostslayer":(15,"Blood Curse of the Exorcist"),"Order of the Mutant":(15,"Blood Curse of Corrosion"),
              "Order of the Lycan":(18,"Blood Curse of the Howl"),"Order of the Profane Soul":(18,"Blood Curse of the Souleater")}.get(subclass)
        if free and l>=free[0]:curses.extend(printed_choices(cls,l,subclass,(free[1],)))
        rites=[] if l<2 else ["fire",*(["cold"] if l>=7 else []),*(["psychic"] if l>=14 else [])]
        if subclass=="Order of the Ghostslayer" and l>=3:rites.append("radiant")
        formulas=[];potions=[]
        if subclass=="Order of the Mutant" and l>=3:
            choices=("Celerity","Sagacity","Rapidity","Alluring","Reconstruction","Cruelty","Precision","Mobile")
            formulas=list(printed_choices(cls,l,subclass,choices[:4+sum(l>=q for q in (7,11,15,18))]))
            potions=["Celerity"]
            if l>=7:potions.append("Sagacity" if "int" in mode else "Rapidity")
            if l>=15:potions.append("Cruelty")
        return dict(family="bloodHunter",style=("Archery" if bow else "Dueling") if l>=2 else "",archer=bow,
                    primaryNear=not bow,curses=curses,rites=rites,riteDefault="radiant" if "radiant" in rites else "fire",
                    hemocraft="wis" if "wis" in mode else "int",hands="longbow" if bow else "rapierShield",formulas=formulas,mutagens=potions)
    if cls=="Illrigger":
        chosen=ILL_BOONS.get(subclass,ILL_BOONS[""])
        # The guard declaration spends its first known boon on protecting an ally.
        if mode=="守阵" and chosen[0]!="Abating Seal":chosen=("Abating Seal",*chosen[1:])
        count=numeric(raw_table(base_subject(cls),l,"Interdict Boons"))
        paid=printed_choices(cls,l,subclass,chosen[:count]);extra=granted_boons(subclass,l)
        assert not set(paid)&set(extra)
        return dict(family="illrigger",mastery=("Inexorable" if mode=="守阵" else "Lies") if l>=2 else "",
                    boons=[*paid,*extra],paidBoons=list(paid),grantedBoons=list(extra),primaryNear=True,meleeType="Longsword",
                    terrorType="necrotic",hands="longswordShield",contract=subclass)
    if cls=="Psion":
        plan=PSION.get(mode,PSION["救援"]);count=0 if l<2 else 2+sum(l>=i for i in (5,10,13,17))
        return dict(family="psion",disciplines=list(printed_choices(cls,l,subclass,plan[1][:count])),
                    ninth=plan[0] if l>=17 else "",disciplineBudget=count,psychicMode=False)
    return dict(family="pugilist",offensiveEquipment=mode=="拳套进攻",primaryNear=True,
                unarmored=True,shield=False,subclass=subclass)


def apply_weapon(c,near,w):
    plan=profile(c)
    if not plan:return
    family=plan["family"]
    if family=="bloodHunter":
        if near:
            w.update(name="Rapier",die=8,type="piercing",mastery="Vex",range=5,
                     hit=c.stat("dex")+c.prof,flat=c.stat("dex")+2*(plan["style"]=="Dueling"))
        elif plan["archer"]:
            w.update(name="Longbow",die=8,type="piercing",mastery="Slow",range=150,longRange=600,
                     hit=c.stat("dex")+c.prof+2*(plan["style"]=="Archery"),flat=c.stat("dex"))
        else:
            w.update(name="Dagger",die=4,type="piercing",mastery="Nick",range=20,longRange=60,
                     hit=c.stat("dex")+c.prof,flat=c.stat("dex"),thrown=True)
    if family=="illrigger":
        if near:
            stat="cha" if plan["mastery"]=="Lies" else "str"
            w.update(name="Longsword",type="slashing",die=8,hit=c.prof+c.stat(stat),flat=c.stat(stat),mastery="Sap",range=5,edge=0)
        else:
            w.update(name="Javelin",type="piercing",die=6,hit=c.prof+c.stat("str"),flat=c.stat("str"),mastery="Slow",range=30,longRange=120,thrown=True,edge=0)
    if family=="pugilist" and near:
        gear=c.book_item or {};item=gear.get("weaponRoute","")
        armed=bool(item) or plan["offensiveEquipment"]
        w.update(name=item or ("Brass Knuckles" if armed else "Unarmed Strike"),type=PUG_WEAPONS[item][0] if item else "bludgeoning",
                 flat=c.stat("str")+int(gear.get("damage",0) if item else 0),
                 hit=c.prof+c.stat("str")+int(gear.get("hit",0) if item else 0),unarmed=not armed,
                 pugilistWeapon=armed,magic=bool(item),itemTrigger=PUG_WEAPONS[item][1] if item else "")
    if family=="pugilist" and not near:
        from body_pools import dice_value
        n,d=dice_value(raw_table(base_subject("Pugilist"),c.lv,"Fisticuffs"))
        w.update(name="Javelin",type="piercing",dice=n,die=d,hit=c.prof+c.stat("str"),flat=c.stat("str"),
                 range=30,longRange=120,edge=0,thrown=True,pugilistWeapon=True,unarmed=False)
    if family in ("monsterHunter","revisedRanger","ambuscadeRanger") and not near:
        added=c.stat("int") if family=="monsterHunter" and c.lv>=5 else 0
        w.update(name="Longbow",hit=c.stat("dex")+c.prof+added+2*(plan["style"]=="Archery"),flat=c.stat("dex")+added,
                 die=8,dice=1,type="piercing",range=150,longRange=600,mastery="Slow",edge=0)
    if family=="magus":
        if near:w.update(name="Rapier",hit=c.stat("dex")+c.prof,flat=c.stat("dex")+2*(plan["style"]=="Dueling"),die=8,type="piercing",range=5,mastery="Vex")
        else:w.update(name="Dagger",hit=c.stat("dex")+c.prof,flat=c.stat("dex"),die=4,type="piercing",range=20,longRange=60,thrown=True,mastery="")
    if family=="middleEarth" and plan.get("style"):
        if near:
            w.update(name="Longsword",type="slashing",dice=1,die=8,range=5,hit=c.stat("str")+c.prof,
                     flat=c.stat("str")+2*(plan["style"]=="Dueling"),edge=0)
        elif plan["style"]=="Archery":
            w.update(name="Longbow",type="piercing",dice=1,die=8,range=150,longRange=600,hit=c.stat("dex")+c.prof+2,flat=c.stat("dex"),edge=0)
        else:
            w.update(name="Spear",type="piercing",dice=1,die=6,range=20,longRange=60,hit=c.stat("str")+c.prof,flat=c.stat("str"),edge=0,thrown=True)
    if "primaryNear" in plan:w["primary"]=near==plan["primaryNear"]
