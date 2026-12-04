"""Persistent, legal elective choices of the other expansion classes."""
from functools import cache
from library import load
from casting_book import base_subject

KINDRED={
    "":("Alacrity","Hardened Skin","Daywalker","Forceful Presence","Touch of Darkness"),
    "Brujah":("Alacrity","Lethal Body","Hardened Skin","Daywalker","Self-Control"),
    "Gangrel":("Feral Whispers","Hardened Skin","Lethal Body","Alacrity","Daywalker"),
    "Lasombra":("Touch of Darkness","Convincing Thoughts","Forceful Presence","Vitae Concentration","Alacrity"),
    "Nosferatu":("Touch of Darkness","Cloak of Shadows","Heightened Senses","Daywalker","Alacrity"),
    "Toreador":("Forceful Presence","Convincing Thoughts","Alacrity","Heightened Senses","Daywalker"),
    "Ventrue":("Mind Tricks","Convincing Thoughts","Hardened Skin","Forceful Presence","Daywalker"),
}
@cache
def kindred_feats():
    return {f["name"]:f for f in load(base_subject("Kindred").path)["feat"] if f.get("category")=="KF"}

@cache
def career(cls,level,subclass,mode=""):
    if cls=="Kindred":
        feat=KINDRED.get(subclass,KINDRED[""])
        chosen=feat[:sum(level>=k for k in (2,7,10,13,17))]
        for n,gate in zip(chosen,(2,7,10,13,17)):
            rec=kindred_feats()[n]
            assert any(req.get('level',{}).get('level',1)<=gate for req in rec.get('prerequisite',[{}])),(n,gate)
        return dict(family="kindred",feats=list(chosen),hardenedResistance="slashing" if "Hardened Skin" in chosen else "",
                    primaryNear=True,clan=subclass)
    if cls=="Magus":
        return dict(family="magus",style="Dueling" if level>=2 else "",primaryNear=True,highSurge="Disintegrate" if level>=18 else "",
                    shielding="force" if level>=15 else "",eyeRange=60)
    if cls=="Monster Hunter":
        return dict(family="monsterHunter",style="Archery" if level>=2 else "",primaryNear=False,
                    grimoire=["monstrosity","undead",*(["fiend"] if level>=6 else []),*(["aberration"] if level>=13 else [])],
                    grimoireLanguage="Deep Speech")
    if cls=="Gunslinger":return dict(family="gunslinger",primaryNear=False,style="Archery")
    if cls=="Ranger (Revised)":return dict(family="revisedRanger",primaryNear=False,style="Archery" if level>=2 else "",
                    favoredTypes=["monstrosity",*(["fiend"] if level>=6 else [])])
    if cls=="Ranger (Ambuscade)":return dict(family="ambuscadeRanger",primaryNear=False,style="Archery" if level>=2 else "",favoredTerrain="forest")
    if cls in ("Captain","Champion","Messenger","Scholar","Treasure Hunter","Warden"):
        return dict(family="middleEarth",calling=cls,primaryNear=cls in ("Captain","Champion","Warden") and subclass!="Sharp-Shooter",
                    favoredTypes=(["orc",*(["undead"] if level>=6 else []),*(["monstrosity"] if level>=10 else [])] if cls=="Warden" else []),
                    territory="Arthedain" if cls=="Warden" else "",loreDie=(10 if level>=10 else 8 if level>=5 else 6) if cls=="Scholar" else 0,
                    style=("Archery" if subclass=="Sharp-Shooter" else "Dueling") if cls in ("Captain","Champion","Warden") and level>=(2 if cls in ("Captain","Warden") else 1) else "")
    if cls in ("Expert Sidekick","Warrior Sidekick","Spellcaster Sidekick"):
        role=mode.split("/")[0]
        return dict(family="sidekick",calling=cls,role=role,school=("A" if role=="healer" else "V") if cls=="Spellcaster Sidekick" and level>=14 else "")
    if cls=="Mystic":return dict(family="mystic",telepathy=120 if level>=2 else 0)
    # Warlord, Tamer and Apothecary already have separate native, source-
    # specific resource engines. Do not create a second class resource pool.
    return {}

def extra_spells(c,current):
    choices,always,free,expanded,book,cans,once=current
    p=career(c.cls,c.lv,c.source.name if not c.source.base else "",c.mode)
    if p.get("family")=="magus" and p["highSurge"]:
        free=frozenset(free)|{p["highSurge"]}
    if p.get("family")=="kindred":
        # These are limited innate casts from the actual feat, never free PHB
        # preparation or extra spell slots; the event engine owns their PB pool.
        gifts=[]
        if "Convincing Thoughts" in p["feats"]:gifts.append("Charm Person")
        if "Mind Tricks" in p["feats"]:gifts.append("Command")
        free=frozenset(free)|set(gifts)
    return choices,always,free,expanded,book,cans,once
