"""A separate paid sensitivity releases one genuine, duplicated ordinary preparation."""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from barbs_inputs import WORK, packed, save
from barbs_profiles import ORIGINAL, SPELL
from library import write,write_bytes
from dpr.resource_matrix.model import spell_data

CANDIDATES={
    "Bard":("Dissonant Whispers","Detect Magic","Silence","Enhance Ability","Disguise Self","Faerie Fire","Healing Word","Command"),
    "Sorcerer":("Magic Missile","Shield","Mage Armor","Mirror Image","Invisibility","Feather Fall","Silent Image","Web","Sleep"),
    "Wizard":("Magic Missile","Feather Fall","Detect Magic","Web","Invisibility","Counterspell","Fireball","Arcane Eye","Disguise Self","Contact Other Plane"),
    "Cleric":("Bless","Command","Aid","Silence","Detect Magic","Lesser Restoration","Protection from Evil and Good","Shield of Faith"),
    "Druid":("Entangle","Goodberry","Longstrider","Faerie Fire","Healing Word","Lesser Restoration","Detect Magic","Fog Cloud"),
    "Paladin":("Bless","Command","Cure Wounds","Shield of Faith","Protection from Evil and Good","Aid","Heroism","Divine Favor"),
    "Ranger":("Goodberry","Longstrider","Entangle","Fog Cloud","Ensnaring Strike","Hail of Thorns","Detect Magic","Lesser Restoration"),
    "Warlock":("Hex","Armor of Agathys","Charm Person","Protection from Evil and Good","Invisibility","Misty Step","Suggestion","Hold Person"),
    "Artificer":("Cure Wounds","Faerie Fire","Grease","Detect Magic","Feather Fall","Aid","Web","Lesser Restoration"),
    "Fighter":("Magic Missile","Absorb Elements","Shield","Longstrider","Find Familiar","Feather Fall","Detect Magic"),
    "Rogue":("Disguise Self","Silent Image","Shield","Find Familiar","Feather Fall","Comprehend Languages","Detect Magic"),
    "Monk":("Magic Missile","Shield","Fog Cloud","Feather Fall","Sleep","Misty Step","Mirror Image")}


def release(card,grants):
    normal=card["releasable"];matches=[n for n in grants if n in normal]
    if not matches:return None
    cls=card["cls"];pool=CANDIDATES.get(cls,())
    if cls=="Wizard":
        known_book=set(card.get("shortBook",()))|set(card.get("longBook",()))|set(card.get("ritual",()))
        pool=tuple(n for n in (*pool,*sorted(known_book)) if n in known_book)
    eligible="Wizard" if cls in ("Rogue","Fighter") else "Sorcerer" if cls=="Monk" else cls
    max_slot=max((i for i,v in enumerate(card["slots"],1) if v),default=0)
    replacement=next((s for s in pool if s not in card["known"] and s in spell_data() and
                      0<spell_data()[s][0]["level"]<=max_slot and eligible in spell_data()[s][1]),None)
    if not replacement:return None
    spent=matches[0];card["releasable"]=[replacement if s==spent else s for s in normal]
    card["known"]=list(dict.fromkeys([*card["known"],replacement]))
    if card.get("publication"):
        card["publication"]["innateKnown"]=list(dict.fromkeys([*card["publication"].get("innateKnown",()),replacement]))
    return spent,replacement


def run(lvs):
    dst=WORK/"refund-inputs";dst.mkdir(parents=True,exist_ok=True)
    source=WORK/"inputs/purchases";shutil.copyfile(source/"world.json.gz",dst/"world.json.gz")
    receipts=[]
    for lv in lvs:
        data=packed(source/f"level-{lv}.json.gz")
        seen=set()
        for key,windows in data["families"].items():
            kind=key.split(" :: ")[-1]
            if kind not in ("rote","fey"):continue
            pulled=set()
            for stocks in windows:
                for offers in stocks:
                    for ids,w in offers:
                        if w>0:pulled.update(ids)
            for ix in sorted(pulled):
                record=data["profiles"][ix].get("barbsPurchase")
                if not record:continue
                modes=(("legacy",("Charm Person","Mass Suggestion")),("on",(SPELL,"Mass Suggestion")),
                       ("off",("Charm Person","Mass Suggestion"))) if kind=="rote" else (("on",(SPELL,"Misty Step")),("off",("Bless","Misty Step")))
                for m,grants in modes:
                    if (ix,m) in seen:continue
                    seen.add((ix,m))
                    card=record[m];before=len(card["releasable"]);result=release(card,grants)
                    if not result:continue
                    assert len(set(card["releasable"]))==before
                    receipts.append((key,lv,ix,m,*result))
        save(dst/f"level-{lv}.json.gz",data)
    write("barbs-released-paid-slots.csv.gz",["身份及购入路线","等级","人物配置索引","条件","释放的普通格","合法换入法术"],receipts)
    print("额外常备后用一次合法换备调整普通格",len(receipts),"个实际配置位置",flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--levels",type=int,nargs="+",default=[4,9,19,20]);a=p.parse_args();run(a.levels)
