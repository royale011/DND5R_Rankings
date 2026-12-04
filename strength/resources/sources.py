"""Approved publications and their individual source objects. All locators refer to the original input."""
from __future__ import annotations

from collections import defaultdict
import json
from functools import cache
from pathlib import Path
import subprocess
import sys

from .schema import digest,normal

ROOT=Path(__file__).resolve().parents[2]
NOTES=ROOT/"docs/work-notes/published-coverage"
EN=ROOT/"5etools-src/data"
UA=ROOT/"5etools-unearthed-arcana"
HB=ROOT/"5etools-homebrew"

PLAYER_TYPES=set(("class subclass classFeature subclassFeature feat spell optionalfeature psionic race subrace "
   "background baseitem item magicvariant itemGroup itemMastery itemProperty itemType reward boon charoption "
   "skill sense language vehicle vehicleUpgrade action condition status variantrule monster").split())
RULE_TYPES={"classFeature","subclassFeature","itemProperty","itemType","skill","sense","action","condition","status","variantrule"}
FILES=("actions","backgrounds","charcreationoptions","conditionsdiseases","feats","items","items-base","itemgroups","languages",
       "magicvariants","optionalfeatures","psionics","races","rewards","senses","skills","variantrules","vehicles","vehicles-upgrades")

class PublishedFloat(float):
    def __new__(cls,literal):
        x=super().__new__(cls,literal);x.literal=literal;return x
    def __str__(self):
        return self.literal

def fetch(path):
    return json.loads(path.read_bytes(),parse_float=PublishedFloat)

def at_pointer(doc,pointer):
    for key in pointer.lstrip("/").split("/") if pointer else ():
        key=key.replace("~1","/").replace("~0","~")
        doc=doc[int(key)] if isinstance(doc,list) else doc[key]
    return doc

def reldoc(path):
    return path.resolve().relative_to(ROOT).as_posix()

@cache
def projects():
    if str(NOTES) not in sys.path:sys.path.insert(0,str(NOTES))
    from library import catalogue,registry
    return catalogue()[0],registry()

@cache
def revisions():
    dirs=("5etools-src","5etools-homebrew","5etools-unearthed-arcana","DND2014_legacy","5etools-cn","DND5e_chm")
    return {d:subprocess.check_output(["git","-C",str(ROOT/d),"rev-parse","HEAD"],text=True).strip() for d in dirs if (ROOT/d).is_dir()}

def version(path):
    part=Path(path).parts[0]
    return revisions().get(part)

def qualify(kind,obj):
    if kind=="classFeature":
        return "|".join(str(obj.get(k,"")) for k in ("className","classSource","level"))
    if kind=="subclassFeature":
        return "|".join(str(obj.get(k,"")) for k in ("className","classSource","subclassShortName","subclassSource","level"))
    if kind=="subclass":
        return "|".join(str(obj.get(k,"")) for k in ("className","classSource"))
    if kind=="subrace":
        return "|".join(str(obj.get(k,"")) for k in ("raceName","raceSource"))
    return ""

def base_source(obj):
    return obj.get("source") or obj.get("inherits",{}).get("source")

def publication_titles():
    titles={}
    for name,key in (("books","book"),("adventures","adventure")):
        for d in fetch(EN/(name+".json"))[key]:
            titles[d.get("source",d["id"])]=d["name"]
    _,(_,_,_,metadata,_)=projects()
    titles.update({k:v.get("full",k) for k,v in metadata.items()})
    titles["KibblesWarlordPlayerPack"]="The Warlord Class for D&D 2024 [D&D Beyond #316]"
    titles["MODEL"]="5R selection and derived-rule vocabulary"
    return titles

def admitted_files():
    identities,(_,_,bookfiles,meta,_)=projects()
    from books import scope,optional_shelves,VALDA_UPDATE
    seen_books={s.source for s in identities.values()}|{s.book for s in identities.values()}|{VALDA_UPDATE}
    for s in identities.values():seen_books.update(scope(s,True)|optional_shelves(s,True))
    # The publication-level marker is accepted independently from whether this book has a class.
    # Listing another volume in a publisher catalogue does not confer a shelf for its spells or items.
    partner={b for b,metadata in meta.items() if metadata.get("partnered") or b in seen_books}
    external={p for b in partner for p in bookfiles.get(b,()) if p.is_relative_to(HB)}
    valda=HB/"collection/Mage Hand Press; Valda's Spire of Secrets - 2024.json"
    if valda.exists():external.add(valda)
    official=[EN/(name+".json") for name in FILES if (EN/(name+".json")).is_file()]
    for folder in ("class","spells","bestiary"):
        official+=sorted((EN/folder).glob(f"{folder}-*.json"))
    ua_files=sorted({UA/rel for rel in fetch(UA/"_generated/index-sources.json").values() if (UA/rel).is_file()})
    return [(p,'native',None) for p in sorted(set(official))]+[(p,'ua',None) for p in ua_files]+[(p,'partner',partner) for p in sorted(external)]

def resource_records():
    """Yield origin, source, kind, object, relative file and exact JSON pointer."""
    for p,origin,permitted in admitted_files():
        data=fetch(p);path=reldoc(p)
        for kind,rows in data.items():
            if kind not in PLAYER_TYPES or not isinstance(rows,list):continue
            for ix,r in enumerate(rows):
                if not isinstance(r,dict):continue
                source=base_source(r)
                if not source or (permitted is not None and source not in permitted):continue
                if not (r.get("name") or r.get("abbreviation")):continue
                yield origin,source,kind,r,path,f"/{kind}/{ix}"

def errata_and_extras():
    # These 316 records are attributed to the digital rights holder via its entry numbers.
    from warlord_pack import assets
    p=NOTES/"warlord-pack-assets.json";manifest=fetch(p);pub="KibblesWarlordPlayerPack"
    for kind in ("feat","spell"):
        for i,entry in enumerate(manifest[kind+"s"]):
            q=assets(kind).get(entry["name"])
            if q:
                yield "partner",pub,kind,q,reldoc(p),f"/{kind}s/{i}"
    p=NOTES/"warlord-banners.json"
    for i,u in enumerate(fetch(p)["items"]):
        q={"source":pub,**u,"type":"RD","reqAttune":"by a Warlord","requiresHeldInHand":True}
        yield "partner",pub,"item",q,reldoc(p),f"/items/{i}"

def contains(name,source,kind):
    """True when explicitly superseded per identity/version (historical objects remain addressable)."""
    from library import EXCLUDED
    if source in EXCLUDED:return True
    if kind=="subclass" and (name,source) in {("Purple Dragon Knight (Banneret)","SCAG"),("Bladesinging","TCE")}:
        return True
    return False

@cache
def chapter():
    path=EN/"book/book-xphb.json";doc=fetch(path);sections={}
    def walk(x,ptr):
        if isinstance(x,dict):
            if isinstance(x.get("name"),str):sections.setdefault(normal(x["name"]),[]).append((ptr,x))
            for k,v in x.items():walk(v,ptr+"/"+k)
        elif isinstance(x,list):
            for ix,v in enumerate(x):walk(v,ptr+"/"+str(ix))
    walk(doc,"")
    return reldoc(path),sections
