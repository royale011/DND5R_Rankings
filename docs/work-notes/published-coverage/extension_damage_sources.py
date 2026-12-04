"""Version-locked extension classes, fixed choices, and the actual printed character sheet."""
from dataclasses import dataclass
from functools import cache,cached_property
import csv
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT))
from library import CORE,catalogue,plain
from casting_book import base_subject,raw_table,numeric
from books import scope,optional_shelves
from characters import cards,weapon_sheet,PublishedCard
from dataclasses import fields
from character_spells import db,spell_shelf
from body_pools import class_pack
from dpr.resource_matrix.model import tier


@cache
def subjects():
    return {k:s for k,s in catalogue()[0].items() if s.cls not in CORE and s.group!="同书本职配对对照"}


def shelves(s,linked=False):
    return tuple(sorted(optional_shelves(s,linked)))


@cache
def source_features(key):
    s=subjects()[key];b=base_subject(s.cls)
    return tuple((g,f,b if source is b else s) for source in ([b] if s.base else [b,s]) for g,f in source.features)


def book_key(key,related):
    return key+(" [仅换Flawed Reconstruction]" if related==2 else " [关联出版物]" if related else "")


def book_cases(s):
    out=[0]
    if shelves(s,True)!=shelves(s):out.append(1)
    if s.key=="Gunslinger/Spellslinger/ValdaGunslinger":out.append(2)
    return out


SHELF_NAMES=("原书","关联","关联单换")
@cache
def selective_spells(lv):
    with (HERE/"valda-selective-loadouts.csv").open(encoding="utf-8-sig",newline="") as fp:
        r=next(q for q in csv.DictReader(fp) if q["配置"]=="selective" and int(q["等级"])==lv)
    return tuple(v for v in r["本级实际环法表"].split(" | ") if v)


def hashtext(text):
    return hashlib.sha256(text.encode("utf8")).hexdigest()


@dataclass(frozen=True)
class Sheet:
    person:object
    career:str="ordinary"
    snapshot:tuple|None=None
    selective:bool=False
    @property
    def key(self):return self.person.key
    @property
    def cls(self):return self.person.cls
    @property
    def lv(self):return self.person.lv
    @property
    def subject(self):return subjects()[self.key]
    @property
    def pb(self):return self.person.prof
    @property
    def mod(self):return self.person.prime
    @property
    def dc(self):return 8+self.pb+self.mod
    @property
    def slot_counts(self):return tuple(self.person.slots)
    @property
    def pool(self):return self.snapshot if self.snapshot is not None else tuple(sorted((r for r,n in enumerate(self.slot_counts,1) for _ in range(n)),reverse=True))
    @property
    def pact(self):return self.cls=="Apothecary" or bool(self.subject.branch)
    def budget(self,repeat):
        return self.pool[1::2] if repeat and (not self.pact or self.snapshot is not None) else self.pool
    @cached_property
    def data(self):return class_pack(self.person)
    @cached_property
    def features(self):
        return {f["name"]:plain(f.get("entries",[])) for g,f,src in source_features(self.key) if g<=self.lv}
    @cached_property
    def effects(self):return tuple(self.person.effects)
    @cached_property
    def spells(self):return db(self.key,self.person.related or self.selective)
    @cached_property
    def known(self):
        prepared,automatic,free,_,_,cantrips,once=self.person.sheet_data
        names=set(selective_spells(self.lv) if self.selective else prepared)|set(automatic)|set(free)|set(cantrips)|set(once)
        from dpr.resource_matrix.subclasses.resources import EVOCATION,CONJURATION
        general=self.career.split("+")[0]
        if general in ("evocation","conjuration"):
            names.update(n for n in (EVOCATION if general=="evocation" else CONJURATION)
                         if n in self.spells and self.spells[n]["level"]<=max(self.pool,default=0))
        if "+simulacrum" in self.career:names.add("Simulacrum")
        if "+magen" in self.career:names.add("Create Magen")
        names.update(self.formulas)
        return names
    @cached_property
    def formulas(self):
        if self.cls!="Apothecary":return {}
        from apothecary_formulas import formula_choices
        return formula_choices(self.lv,self.person.mode)
    def class_spells(self):
        return bool(self.pool) and (self.has("Spellcasting") or self.has("Apothecary Magic") or self.has("Pact Magic"))
    @cached_property
    def legal(self):return spell_shelf(self.key,self.person.mode,self.person.related)
    @cached_property
    def cantrips(self):return set(self.person.sheet_data[5])
    def stat(self,name):return self.person.stat(name)
    @property
    def arm(self):return getattr(self.person,"dpr_arm","") or "printed"
    def has(self,name):return name in self.features
    def value(self,name,default=0):return numeric(raw_table(base_subject(self.cls),self.lv,name)) or default
    @cached_property
    def source_digest(self):
        row=[(g,f["name"],src.source,f.get("entries",[])) for g,f,src in source_features(self.key) if g<=self.lv]
        return hashtext(json.dumps(row,sort_keys=True,ensure_ascii=False,separators=(",",":")))
    @property
    def label(self):
        p=self.person
        label="|".join(str(v) for v in (p.mode,p.variant,p.branch,self.arm,self.career))
        return label+("|316="+(p.source_feat or "ASI")+"|"+p.kit if hasattr(p,"pack_data") else "")
    @cached_property
    def printed_weapons(self):
        if self.cls=="Warlord" and hasattr(self.person,"pack_data"):
            from warlord_pack_cards import weapons
            far,near=weapons(self.person)
            return {False:far,True:near}
        return {near:physical_weapon(self,near,weapon_sheet(self.person,near)) for near in (False,True)}


@dataclass(frozen=True)
class DamageCard(PublishedCard):
    dpr_arm:str=""
    dpr_scores:tuple=()
    def stat(self,key):
        import physiology
        return (self.dpr_scores[physiology.ATTR.index(key)]-10)//2 if self.dpr_scores else super().stat(key)


def armed_card(c,arm,feat):
    import physiology as body
    if not arm and feat=="ordinary":return c
    cls=c.cls;row=list(body.scores(cls,1,c.mode,0))
    original=body.attack_stat(c);primary=body.casting_stat(c)
    weapon=("dex" if arm in ("archer","dual") else "str" if arm=="heavy" else original)
    if arm and original!=weapon:
        a,b=body.ATTR.index(original),body.ATTR.index(weapon);row[a],row[b]=row[b],row[a]
    order=list(dict.fromkeys(([primary,weapon] if cls in ("Psion","Mystic","Magus","Tamer","Apothecary","Kindred","Scholar","Spellcaster Sidekick") else [weapon,primary])+["con","wis","dex"]))
    gates={lv for lv,n in body.features(cls) if n in ("Ability Score Improvement","Epic Boon","Virtue") and lv<=c.lv}
    for lv in sorted(gates):
        if lv==4 and feat!="ordinary":
            attr=primary if primary in ("int","wis","cha") else max(("int","wis","cha"),key=lambda k:row[body.ATTR.index(k)])
            i=body.ATTR.index(attr);row[i]=min(20,row[i]+1);continue
        if lv==4 and arm in ("dual","heavy"):
            attr="dex" if arm=="dual" else "str";i=body.ATTR.index(attr);row[i]=min(20,row[i]+1);continue
        pts=1 if lv==19 and cls in ("Blood Hunter","Illrigger","Mystic","Pugilist","Kindred","Monster Hunter","Gunslinger","Magus","Psion") else 2
        for _ in range(pts):
            cap=30 if lv==19 and pts==1 else 20
            ix=next((body.ATTR.index(k) for k in order if row[body.ATTR.index(k)]<cap),None)
            if ix is not None:row[ix]+=1
    if c.lv==20 and cls in ("Magus","Kindred","Pugilist"):
        for k in {"Magus":("int","dex"),"Kindred":("dex","con","wis","cha"),"Pugilist":("str","con")}[cls]:
            i=body.ATTR.index(k);row[i]=min(25 if cls=="Kindred" else 23,row[i]+2)
    return DamageCard(**{f.name:getattr(c,f.name) for f in fields(PublishedCard)},dpr_arm=arm,dpr_scores=tuple(row))


def arm_choices(s):
    # Choices are locked at creation and shared by all six measurements. The
    # armed books themselves grant the training; a general feat is paid at 4.
    if s.cls in ("Captain","Champion"):return (("heavy",.45),("shield",.35),("archer",.20))
    if s.cls in ("Ranger (Revised)","Ranger (Ambuscade)","Monster Hunter"):return (("archer",.60),("dual",.30),("shield",.10))
    if s.cls=="Warden":return (("archer",.45),("dual",.25),("shield",.30))
    if s.cls=="Magus":return (("shield",.60),("archer",.20),("dual",.20))
    if s.cls=="Gunslinger":
        return (("rifle",.30),("pistol",.55),("area",.15)) if s.name=="Pistolero" else (("rifle",.5),("pistol",.25),("area",.25))
    return (("",1.),)


def physical_weapon(s,near,w):
    if s.cls=="Gunslinger" and not near:
        from books import assets
        name={"area":"Blunderbuss","rifle":"Musket","pistol":"Pistol"}.get(s.arm,"Musket")
        item=assets("ValdaGunslinger","baseitem")[name];rng,long=map(int,item["range"].split("/"))
        count,face=map(int,item["dmg1"].split("d"))
        return {**w,"name":name,"hit":s.pb+s.stat("dex")+2,"flat":s.stat("dex"),"dice":count,"die":face,
                "range":rng,"longRange":long,"loading":True,"weaponAbility":"dex","overkill":s.lv>=11,
                "mastery":item["mastery"][0].split("|")[0]}
    if s.cls in ("Blood Hunter","Illrigger","Gunslinger","Pugilist","Expert Sidekick","Warrior Sidekick","Spellcaster Sidekick"):return w
    if s.arm=="printed" and s.cls=="Warlord":return w
    from casting_book import base_subject
    prof=base_subject(s.cls).obj.get("startingProficiencies",{}).get("weapons",[]);martial="martial" in prof
    f=s.has("Fighting Style")
    if near:
        if s.arm=="heavy":name,face,attr,mastery="Halberd",10,"str","Cleave"
        elif s.arm=="dual":name,face,attr,mastery="Shortsword",6,"dex","Vex"
        elif s.arm=="archer":name,face,attr,mastery="Rapier",8,"dex","Vex"
        elif s.arm=="shield":name,face,attr,mastery=("Rapier",8,"dex","Vex") if s.stat("dex")>s.stat("str") else ("Longsword",8,"str","Sap")
        elif s.cls in ("Messenger","Treasure Hunter","Apothecary","Kindred"):name,face,attr,mastery="Shortsword",6,"dex","Vex"
        elif s.stat("dex")>s.stat("str"):name,face,attr,mastery="Dagger",4,"dex","Nick"
        else:name,face,attr,mastery="Quarterstaff",6,"str","Topple"
        reach=10 if name=="Halberd" else 5
    elif s.arm in ("heavy","shield") and s.stat("str")>s.stat("dex"):
        name,face,attr,mastery,reach="Javelin",6,"str","Slow",30
    elif martial or s.arm=="archer":name,face,attr,mastery,reach="Longbow",8,"dex","Slow",150
    else:name,face,attr,mastery,reach="Light Crossbow",8,"dex","Slow",80
    mod=s.stat(attr);hit=mod+s.pb+2*(f and s.arm=="archer" and not near)
    flat=mod+2*(f and s.arm=="shield" and near)
    if s.cls=="Monster Hunter" and s.lv>=5:hit+=s.stat("int");flat+=s.stat("int")
    trained=s.has("Weapon Mastery") or s.cls in ("Ranger (Revised)","Ranger (Ambuscade)","Captain","Champion","Warden")
    return dict(name=name,hit=hit,dice=1,die=face,flat=flat,edge=0,crit=20,range=reach,mastery=mastery if trained else "",
                weaponAbility=attr,thrown=name=="Javelin",longRange=120 if name=="Javelin" else reach)


def cohort(key,level,related=False):
    s=subjects()[key]
    if not 1<=level<=s.limit:raise ValueError((key,level,"超出印刷上限"))
    result=[]
    if s.cls=="Warlord":
        from warlord_pack import BOOK
        from warlord_pack_cards import choices
        source=choices(key,level,related==1) if s.book==BOOK else cards(key,level,related==1)
        for share,c in source:result.append((share,Sheet(c,selective=related==2)))
        if abs(sum(weight for weight,_ in result)-1)>1e-12:raise ValueError((key,level,"军阀互斥配置未合一"))
        return result
    from dpr.resource_matrix.subclasses.adoption import weight,epic_weight
    for share,p in cards(key,level,related==1):
        if s.cls=="Blood Hunter" and s.name=="Order of the Mutant" and p.ready:p=replace(p,ready=False)
        sheet=Sheet(p,selective=related==2);general={"ordinary":1.};epic={"":1.}
        if sheet.class_spells() and level>=4 and s.cls not in ("Spellcaster Sidekick",):
            comparison=("Sorcerer" if s.cls=="Psion" else "Warlock" if s.cls=="Apothecary" else
                        "Arcane Trickster" if s.branch or s.cls in ("Illrigger","Gunslinger") else
                        "Artificer" if s.cls in ("Magus","Tamer") else "Ranger")
            for feat in ("evocation","conjuration"):
                chance=weight(comparison,level,None,feat)
                if chance:general[feat]=chance;general["ordinary"]-=chance
            if level>=19:
                load=epic_weight(comparison,level)
                if load:epic["+overload"]=load
                for school,suffix,chance in (("I","+simulacrum",.045 if s.cls in ("Psion","Apothecary") else .14),
                                             ("T","+magen",.008 if s.cls in ("Psion","Apothecary") else .003)):
                    if any(r.get("level")==1 and r.get("school")==school for r in sheet.legal.values()):epic[suffix]=chance
                epic[""]=1-sum(w for k,w in epic.items() if k)
        for arm,cost in arm_choices(s):
            selected=general if arm not in ("dual","heavy") or level<4 else {"ordinary":1.}
            for feat,a in selected.items():
                card=armed_card(p,arm,feat)
                for boon,b in epic.items():
                    if a*b:result.append((share*cost*a*b,Sheet(card,feat+boon,selective=related==2)))
    if abs(sum(w for w,_ in result)-1)>1e-12:raise ValueError((key,level,"买定角色卡份额不合"))
    return result
