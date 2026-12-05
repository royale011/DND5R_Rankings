"""Functional choices of the fifteen fixed manuscripts, separately from their measured outcomes."""
from .core import *

ABIL=("str","dex","con","int","wis","cha")
SKILLS=("Athletics","Stealth","Tools","Investigation","Arcana","Perception","Survival","Insight","Persuasion","Deception","Intimidation","Nature","Medicine")
SK_ABIL=("str","dex","dex","int","int","wis","wis","wis","cha","cha","cha","int","wis")


def literary(card, *, ranger_skill="Athletics"):
    n=card["id"].split("：")[-1];l=card["level"];levels=card["levels"];pb=card["proficiency"]
    dex=card["modifiers"]["dex"];wis=card["modifiers"]["wis"]
    get=lambda k:levels.get(k,0)
    know=set();expert=set();adjust={};tools=[];notes=[];armor="";speed=30
    if n=="神术装甲法师":
        know.update(("Stealth","Tools","Insight","Arcana","Sleight of Hand","Religion"));tools=["Thieves' Tools"]
        if get("Wizard")>=2:expert.add("Arcana")
        adjust["Arcana"]=max(1,wis);adjust["Religion"]=max(1,wis)
    elif n=="护甲法师":
        know.update(("Stealth","Tools","Perception","Insight","Arcana","Sleight of Hand"));tools=["Thieves' Tools"]
        if get("Wizard")>=2:expert.add("Arcana")
    elif n=="塔拉什克侦探":
        know.update(("Perception","Survival","Investigation","Arcana","Insight","History","Nature","Medicine","Tools"))
        tools=["Thieves' Tools","Tinker's Tools"]
        if l>=13:expert.add("Investigation")
    elif n=="魔法装备武器平台":
        know.update(("Arcana","Perception","Investigation","Persuasion","Insight","Tools"));tools=["Thieves' Tools","Tinker's Tools"]
    elif n=="远程武器专家":
        know.update(("Stealth","Survival","Perception","Acrobatics","Investigation"));tools=["Cartographer's Tools"]
        if get("Fighter")>=3:know.add("History");tools.append("Woodcarver's Tools")
        if get("Ranger")>=2:expert.add("Perception")
        if get("Ranger"):
            if ranger_skill is None:
                notes.append("The manuscript does not assign the extra printed multiclass Ranger skill; recorded as open.")
            else:
                if ranger_skill not in ("Athletics", "Insight", "Nature", "Animal Handling"):
                    raise ValueError("Expected an untrained Ranger skill from the 2024 multiclass list")
                know.add(ranger_skill)
                notes.append("Ranger 1 multiclass skill: "+ranger_skill+". Human Skillful grants Investigation; Versatile grants Alert.")
    elif n=="形态防御游击":
        know.update(("Animal Handling","Nature","Perception","Survival","Athletics"));tools=["Herbalism Kit","Carpenter's Tools"]
    elif n=="Sorlock 爆发炮台":
        know.update(("Deception","Sleight of Hand","Insight","Intimidation","Perception","Arcana","Persuasion","Stealth"));tools=["Forgery Kit"]
    elif n=="高速多段攻击猎手":
        know.update(("Acrobatics","Athletics","Insight","Stealth","Perception","Tools"));tools=["Thieves' Tools"]
        if get("Ranger"):know.add("Survival")
    elif n=="技能控制混合":
        know.update(("Investigation","Perception","Deception","Insight","Sleight of Hand","Stealth","Arcana","Acrobatics","History","Persuasion","Tools"))
        tools=["Thieves' Tools","Calligrapher's Supplies"];expert.update(("Stealth","Sleight of Hand"))
        if get("Rogue")>=6:expert.update(("Arcana","Investigation"))
        if get("Wizard")>=2:expert.add("History")
    elif n=="Dora 探险支援":
        know.update(("Arcana","Investigation","Tools"));tools=["Thieves' Tools","Tinker's Tools"]
        if get("Artificer")>=3:tools+=["Cartographer's Tools","Calligrapher's Supplies"]
        if get("Rogue"):know.add("Stealth");expert.update(("Investigation","Stealth"))
        notes.append("Unspecified class skill picks fixed to Arcana/Investigation; Rogue multiclass pick and two Expertise choices fixed in this portfolio.")
    elif n in ("Pistolero 中程炮手","咒唤微元素炮台","光环辅助施法者","魅力武器前排") or n.startswith("The Celestial"):
        start=card["first_class"]
        start_set={"Warlock":("Arcana","Investigation"),"Paladin":("Insight","Persuasion"),"Fighter":("Athletics","Perception"),"Bard":("Persuasion","Stealth","Perception")}
        know.update(start_set[start])
        if get("Bard") and start!="Bard":know.add("Persuasion" if "Persuasion" not in know else "Perception")
        if get("Bard")>=2:expert.update(x for x in ("Persuasion","Insight","Investigation","Perception") if x in know and len(expert)<2)
        if n=="魅力武器前排":know.update(("History","Persuasion","Arcana","Athletics","Intimidation"))
        notes.append("Class skill choices left open in the manuscript are explicitly fixed here; no unprinted species or background boon.")
    else:raise ValueError(("no manuscript choices",n))
    if n in ("Dora 探险支援","神术装甲法师","护甲法师","塔拉什克侦探","形态防御游击","魔法装备武器平台"):
        armor="Scale Mail" if l<5 else "Half Plate"
        if n=="塔拉什克侦探" and l>=5:armor="Breastplate"
        ac=(15 if armor=="Half Plate" else 14)+min(2,dex)+2+(n=="护甲法师")
        if n=="魔法装备武器平台":
            a=get("Artificer");ac+=int(a>=2)+int(a>=6)+int(a>=10)+2*int(a>=14)
    elif n=="高速多段攻击猎手":
        ac=10+dex+wis;speed+=10+5*sum(get("Monk")>=v for v in (6,10,14,18)) if get("Monk")>=2 else 0
    elif n=="远程武器专家":
        ac=12+dex+int(get("Ranger")>=2);armor="Studded Leather"
    elif n in ("光环辅助施法者","魅力武器前排") or n.startswith("The Celestial"):
        armor="Chain Mail" if l<5 else "Plate Armor";ac=(16 if l<5 else 18)+2*int(n=="光环辅助施法者")+int(n=="魅力武器前排" and get("Paladin")>=2)
        if card["stats"]["str"]<(13 if l<5 else 15):speed-=10
    elif n in ("Pistolero 中程炮手","咒唤微元素炮台"):
        medium=get("Bard")>=3 or card["first_class"]=="Fighter"
        armor=("Scale Mail" if l<5 else "Half Plate") if medium else "Leather Armor" if l==1 else "Studded Leather"
        ac=((14 if l<5 else 15)+min(2,dex)) if medium else (11 if l==1 else 12)+dex
    elif n=="技能控制混合":
        armor="Leather Armor" if l==1 else "Studded Leather";ac=(11 if l==1 else 12)+dex
    else:ac=10+dex if l==1 else 12+dex
    if any(r["name"]=="Speedy" for r in card["features"]):speed+=10
    skills={k:card["modifiers"][a]+pb*(int(k in know)+int(k in expert))+adjust.get(k,0) for k,a in zip(SKILLS,SK_ABIL,strict=True)}
    if get("Bard")>=2:
        for k in SKILLS:
            if k not in know:skills[k]+=pb//2
    return {"trained":sorted(know),"expertise":sorted(expert),"skills":skills,"extra_skill_modifiers":adjust,"tool_training":tools,
            "armor":armor,"ac":int(ac),"speed":speed,"source":card["source_path"],"choices":notes,
            "equipment_assumption":"For an unspecified mundane upgrade date, the central card purchases it from T2; the manuscript's explicit level supersedes this."}
