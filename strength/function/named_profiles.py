"""Derive functional characters only from the funded manuscript career at this actual level."""
from .core import *
from .named_loadout import literary,SKILLS,ABIL

SHORT={"College of Valor":"Valor","Celestial Patron":"Celestial","Circle of the Moon":"Moon","Arcane Trickster":"Arcane Trickster",
       "Battle Master":"Battle Master","Battle Smith":"Battle Smith","Cartographer":"Cartographer","Hunter":"Hunter","Diviner":"Diviner","Illusionist":"Illusionist","Thief":"Thief"}
WPN={"Dagger":(1,4,"piercing",20,60),"Rapier":(1,8,"piercing",5,5),"Shortsword":(1,6,"piercing",5,5),
     "Greatsword":(2,6,"slashing",5,5),"Quarterstaff":(1,6,"bludgeoning",5,5),"Longbow":(1,8,"piercing",150,600),
     "Light Crossbow":(1,8,"piercing",80,320),"Shortbow":(1,6,"piercing",80,320),"Hand Crossbow":(1,6,"piercing",30,120),
     "Pistol":(1,10,"piercing",30,90),"Dart":(1,4,"piercing",20,60),"Javelin":(1,6,"piercing",30,120),
     "Longsword":(1,8,"slashing",5,5),"Unarmed Strike":(0,1,"bludgeoning",5,5)}


def inputs(card, *, historical=False):
    load=literary(card);levels=card["levels"];spells=card["spells"];saves=card["save_training"]
    short={k:SHORT[n] for k,n in card["subclasses"].items() if n}
    fixed={n for names in spells["always_prepared"].values() for n in names}
    free={n for names in spells["limited_uses"].values() for n in names}
    original={n for names in spells["prepared"].values() for n in names}
    written={n for names in spells["written"].values() for n in names}
    arc=set(spells["arcanum"].values())
    inv=set(card["action_economy"]["invocations"])
    if "Pact of the Chain" in inv:free.add("Find Familiar")
    if "Otherworldly Leap" in inv:free.add("Jump")
    if "Fiendish Vigor" in inv:free.add("False Life")
    known=original|fixed|free|arc
    mods=card["modifiers"];pb=card["proficiency"];lv=card["level"];pools=card["resource_pools"]
    a=card["action_economy"];n=card["id"].split("：")[-1]
    aura=mods["cha"] if levels.get("Paladin",0)>=6 else 0
    ring=int("Ring of Protection" in card.get("locked_equipment",()))
    mon=levels.get("Monk",0);rogue=levels.get("Rogue",0)
    save=[mods[k]+pb*int(k in saves or mon>=14 or rogue>=15 and k in ("wis","cha"))+aura+ring for k in ABIL]
    owners={n:cls for attr in ("prepared","always_prepared","written") for cls,group in spells[attr].items() for n in group}
    for name in sorted(arc):owners[name]="Warlock"
    ability=max(card["spellcasting"],key=lambda c:(levels[c],c==card["first_class"])) if card["spellcasting"] else card["first_class"]
    primary=card["spellcasting"].get(ability,{}).get("mod",mods["wis"] if mon else max(mods["str"],mods["dex"]))
    if not historical and n=='远程武器专家' and 'Magic Initiate (Druid)' in spells['limited_uses']:
        # This manuscript chooses Wisdom at level 1, before Ranger spellcasting.
        primary=mods['wis']
    weapons=[]
    for side in ("far","near"):
        name=card["weapons"][side]
        if name not in WPN:raise ValueError(("manuscript weapon needs a physical profile",name))
        count,die,damage,r,l=WPN[name]
        m=mods["dex"] if name in ("Light Crossbow","Shortbow","Hand Crossbow","Longbow","Pistol","Dart") else max(mods["str"],mods["dex"]) if name in ("Dagger","Rapier","Shortsword") or mon else mods["str"]
        if "Pact of the Blade" in inv and side=="near":m=mods["cha"]
        enhanced=a.get("repeating_shot",{}).get("available",False) and name=="Hand Crossbow"
        if enhanced and short.get("Artificer")=="Battle Smith":m=mods["int"]
        archery=n in ("魔法装备武器平台","远程武器专家") and card.get('fighting_style','Archery')=='Archery'
        style=2 if side=="far" and name in ("Hand Crossbow","Longbow") and levels.get("Fighter") and archery else 0
        if mon and side=="near":die=max(die,pools.get("martial_arts",{}).get("die",6))
        weapons.append({"name":name,"range":r if side=="far" else 5,"longRange":l if side=="far" else 5,"flat":m+int(enhanced),
                        "hit":m+pb+style+int(enhanced),"die":die,"dice":count,"type":damage,"crit":20,"edge":0,
                        "mastery":"Slow" if name=="Longbow" and n in ("远程武器专家","护甲法师") else ""})
    return {**load,"ac":a.get("armor_class",load["ac"]),"primary":primary,"saves":save,"class_levels":levels,"subclass":short,"spell_owners":owners,
            "known":sorted(known),"ordinary_prepared":sorted(original),"always":sorted(fixed),"free":sorted(free),"written":sorted(written),
            "arcanum":sorted(arc),"invocations":sorted(inv),"weapons":weapons,"aura":aura,"resources":pools,"normal_slots":card["spell_slots"],"pact":card["pact_slots"],
            "scope":"one identity and payment history, with genuine class-level and spellcasting-ability gates"}


def raw(card,world, *, historical=False):
    q=inputs(card,historical=historical);levels=card["levels"];total=card["level"];pb=card["proficiency"];mods=card["modifiers"];pools=q["resources"]
    prime=q["primary"];sub=q["subclass"];rays=world["defaultRays"];slug=card["id"].split("：")[-1]
    source_feats={n["name"] for n in card["features"]}
    traits=[]
    if levels.get("Rogue",0)>=7:
        for sk in q["trained"]:traits.append(["skillfloor","Reliable Talent",[sk],10,False])
    saved=q["saves"];gear=["ring"] if "Ring of Protection" in card.get("locked_equipment",()) else []
    if "Repeating Shot (hand crossbow)" in card.get("locked_equipment",()):gear.append("enhanced")
    permissions={"scout":[{"method":"familiar","spell":"Find Familiar"}] if "Find Familiar" in q["known"] else []}
    # Each actual spell belongs to its printed casting ability on the full character.
    owner_dc={n:card["spellcasting"][c]["dc"] for n,c in q["spell_owners"].items() if c in card["spellcasting"]}
    if not historical and slug=='远程武器专家':
        for spell in card['spells']['limited_uses'].get('Magic Initiate (Druid)',()):
            owner_dc[spell]=8+pb+mods['wis']
    released=sorted(set(q["ordinary_prepared"])-set(q["always"])-set(q["free"]))
    sp=q["known"];named={**q,"total":total,"owner_dc":owner_dc,"features":sorted(source_feats),"slug":slug,"economy":card["action_economy"]}
    if not historical and slug=="远程武器专家":
        named.update(style=card.get("fighting_style","Archery"),arrows=20)
        if sub.get("Ranger")=="Hunter":
            named["prey"]="Colossus Slayer"
    at_will=[n for inv,n in (("Pact of the Chain","Find Familiar"),("Otherworldly Leap","Jump"),("Fiendish Vigor","False Life")) if inv in q["invocations"]]
    school=q["subclass"][max(q["subclass"],key=levels.get)] if q["subclass"] else ""
    return {"cls":"Named build","level":total,"short":school,"pb":pb,"prime":prime,"hp":card["hit_points"],"ac":q["ac"],"dc":8+pb+prime,"stat":[mods[s] for s in ABIL],
            "save":saved,"atts":card["action_economy"]["weapon_attacks_per_Attack"],"speed":q["speed"],"hitDieCount":total,"hitDieFaces":8,
            "slots":card["spell_slots"],"known":sp,"free":sorted(set(q["free"])-set(at_will)),"arcanum":q["arcanum"],"mastery":at_will,"ritual":[s for s in q["written"] if world["spells"].get(s,{}).get("ritual")],
            "releasable":released,"shortBook":q["written"] if levels.get("Wizard",0)>=5 else [],"longBook":q["written"],"flex":q["written"],
            "prepCapacity":len(released),"trained":q["trained"],"skills":[q["skills"][s] for s in SKILLS],"skillTraits":traits,"gear":gear,"flags":{},"mode":"",
            "readyDI":False,"greater":False,"lay":bool(levels.get("Paladin")),"inspire":int(bool(levels.get("Bard"))),"stored":"","evocation":False,
            "taskPermissions":permissions,"named":named,"barbsPayment":{"carried":"Silvery Barbs" in sp,"paid":False},
            "publication":{"source":"source manuscript","form":slug,"rules":[],"chassis":{},"weapon":q["weapons"],"rays":[rays[s] for s in sorted(set(sp)|set(q["written"])) if s in rays],
                           "conditionalSlot":[],"cantrip":[s for s in sp if world["spells"].get(s,{}).get("level")==0],"equipment":None,"innateKnown":sp,"feat":""}}
