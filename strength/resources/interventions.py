"""Separate resource ownership, evidenced event usage, and eligible replacement opportunities."""
from __future__ import annotations

from collections import defaultdict
from functools import lru_cache
from fractions import Fraction
import csv
import json
from pathlib import Path
import re

from . import sources
from .schema import digest,pack

SCHEMA="""
CREATE TABLE option_rule(id TEXT PRIMARY KEY,metadata TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE option_pool(identity TEXT NOT NULL,kind TEXT NOT NULL,level INTEGER NOT NULL,
 amount INTEGER NOT NULL,selection TEXT NOT NULL, PRIMARY KEY(identity,kind,level,selection)) WITHOUT ROWID;
CREATE TABLE role_budget(identity TEXT NOT NULL,level INTEGER NOT NULL,slot_rank INTEGER NOT NULL,spellcasting INTEGER NOT NULL,
 PRIMARY KEY(identity,level)) WITHOUT ROWID;
CREATE TABLE filter_grant(donor TEXT NOT NULL,spell_rank INTEGER NOT NULL,list_class TEXT NOT NULL,condition TEXT NOT NULL,
 PRIMARY KEY(donor,spell_rank,list_class,condition)) WITHOUT ROWID;
CREATE TABLE stock(tier INTEGER,rarity TEXT,starting INTEGER NOT NULL,cumulative_party_awards INTEGER NOT NULL,
 PRIMARY KEY(tier,rarity)) WITHOUT ROWID;
CREATE TABLE observation(event TEXT NOT NULL,id TEXT NOT NULL,identity TEXT NOT NULL,lmin INTEGER NOT NULL,lmax INTEGER NOT NULL,
 owner TEXT NOT NULL,kind TEXT NOT NULL,quantity TEXT NOT NULL,unit TEXT NOT NULL,source TEXT NOT NULL,pointer TEXT NOT NULL,
 generation TEXT NOT NULL,PRIMARY KEY(event,id,owner)) WITHOUT ROWID;
CREATE INDEX observed_lookup ON observation(id,lmin,lmax);
"""

@lru_cache(maxsize=32)
def _input_file(path):
    return sources.fetch(sources.ROOT/path)

def write_access(b):
    from .build import sql
    from casting_book import base_subject,slots,top
    from dpr.resource_matrix import model
    from .atoms import subtrees
    from resources import budgets
    from .schema import resource_id
    filename="resource-interventions.sqlite3";db=sql(b.folder/filename,SCHEMA)
    try:
        rars=("common","uncommon","rare","very rare","legendary")
        for row in budgets():
            for n,rarity in enumerate(rars):
                db.execute("INSERT INTO stock VALUES(?,?,?,?)",(row[0],rarity,int(row[-5+n]),int(row[8+n])))
        ss,_=sources.projects()
        for rid,typ,path,ptr,h in b.db.execute("SELECT id,kind,file,pointer,hash FROM resource WHERE kind IN ('class','subclass','optionalfeature','feat','background','race','spell','item','baseitem','magicvariant','subrace','itemMastery') ORDER BY file,pointer"):
            if not path.endswith(".json") or not ptr:continue
            r=sources.at_pointer(_input_file(path),ptr)
            if not isinstance(r,dict):continue
            base=r.get("inherits",{});meta={k:r.get(k,base.get(k)) for k in ("rarity","level","featureType","category","reqAttune","reqAttuneTags","prerequisite","className","classSource","ability","feats","skillProficiencies")
                                                      if k in r or k in base}
            if path.endswith("warlord-banners.json"):
                meta.update(reqAttune="by a Warlord",reqAttuneTags=[{"class":"Warlord"}],hold=True)
            db.execute("INSERT INTO option_rule VALUES(?,?)",(rid,pack(meta)))
            for where,entry in subtrees(r.get("additionalSpells",[]),""):
                if not isinstance(entry,str) or not (where.endswith("/choose") or where.endswith("/all")):continue
                terms=entry.split("|")
                if not all(re.fullmatch(r"(?:level=\d|class=[A-Za-z ]+)",t,re.I) for t in terms):continue
                limits={t.split("=",1)[0].lower():t.split("=",1)[1] for t in terms}
                if set(limits)!={"level","class"}:continue
                db.execute("INSERT OR IGNORE INTO filter_grant VALUES(?,?,?,?)",(rid,int(limits["level"]),limits["class"],where))
        _input_file.cache_clear()
        for key,s in ss.items():
            spell_gates=[r[0] for r in b.db.execute("""SELECT g.level FROM feature_gate g JOIN resource r ON r.id=g.resource_id
                 WHERE g.identity=? AND (lower(r.name) LIKE 'spellcasting%' OR r.name IN ('Pact Magic','Apothecary Magic'))""",(key,))]
            for lv in range(1,s.limit+1):
                native=max(model.slots(s.cls,lv),default=0) if s.cls in model.CLASSES else 0
                rank=max(native,top(slots(key,lv)))
                feature=bool(spell_gates and lv>=min(spell_gates))
                db.execute("INSERT INTO role_budget VALUES(?,?,?,?)",(key,lv,rank,int(feature)))
            for q in ([s] if s.base else [base_subject(s.cls),s]):
                for op in q.obj.get("optionalfeatureProgression",()):
                    if not isinstance(op,dict):continue
                    prog=op.get("progression",{});kinds=op.get("featureType",())
                    for level in range(1,s.limit+1):
                        if isinstance(prog,list):amt=prog[level-1] if len(prog)>=level else 0
                        elif isinstance(prog,dict):
                            gates=[g for g in prog if str(g).isdigit() and int(g)<=level]
                            amt=prog[max(gates,key=int)] if gates else prog.get("*",0)
                        else:continue
                        if not isinstance(amt,int) or amt<1:continue
                        for t in kinds:db.execute("INSERT OR IGNORE INTO option_pool VALUES(?,?,?,?,?)",(key,t,level,amt,op.get("name","")))
        for ref in ("EldritchKnight","ValorTurret"):
            for lv in range(1,21):
                rank=max(model.slots(ref,lv),default=0)
                db.execute("INSERT INTO role_budget VALUES(?,?,?,?)",(ref,lv,rank,int(bool(rank))))
        # A recorded event may relate to both its spell and the single paying
        # feature. The event ID preserves that sharing when auditing usage.
        def observations(file,kind,src,st):
            path=sources.NOTES/file;b.file(sources.reldoc(path),"prior paid event evidence")
            with path.open(encoding="utf-8-sig",newline="") as f:
                for line,row in enumerate(csv.DictReader(f),2):
                    value=row.get(st)
                    if not value or Fraction(value.rstrip("%"))<=0:continue
                    if kind=="surge":
                        ident="Magus/Arcane Order/Magus2024";low=high=int(row["等级"]);owner="actor"
                        found=b.db.execute("SELECT id FROM spell_print WHERE name=?",(row["实际施放"],)).fetchone()
                        ids=[found[0]] if found else []
                        ability=b.lookup("Lesser Spell Surge","subclassFeature","Magus2024")
                        if ability:ids.append(ability)
                        unit="actual payments"
                    elif kind=="nova":
                        ident=row["身份"];t=int(re.search(r'[1-4]',row["Tier"])[0]);low,high=((1,4),(5,10),(11,16),(17,20))[t-1]
                        ids=[b.lookup("Holy Nova","spell","WoW")];owner="actor";unit="average actual casts per observed day; tier aggregate"
                    else:
                        ident=row["身份"];low=high=int(row["实际等级"]);owner="ally"
                        ids=[b.lookup("Silvery Barbs","spell","SCC")];unit="observed allied casts"
                    if ident not in ss:continue
                    path2=sources.reldoc(path);event=digest([path2,line])
                    for rid in ids:
                        if rid:db.execute("INSERT INTO observation VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",(event,rid,ident,low,high,owner,kind,value,unit,path2,str(line),"archived source generation"))
        observations("arcane-order-surge-payments.csv","surge","Magus2024","实际支付次数")
        observations("nova-impact.csv","nova","WoW","每冒险日平均施放次数")
        observations("barbs-ambuscade-unified-effect.csv","paid ally","SCC","队友实际施放数")
        db.commit()
    finally:db.close()
    b.db.execute("INSERT INTO shard VALUES('access','options',?)",(filename,))

HOLD_STATES={"known","prepared","learned","cantrip","ritual","once","mastered","trained","expertise","carried",
             "equipped","companion_equipped","stowed","fixed_sheet_spell","chosen_mutagens","started_with_mutagen",
             "granted_passive","fighting_style","spell_mastery_or_invocation","weapon_loadout_option"}

def holders(cat,rids,*,include_profiles=False,levels=range(1,21)):
    levels=tuple(sorted(set(levels)));items=set(rids)
    rows=[r for r in cat.affected_choices(items,include_profiles=include_profiles,levels=levels) if r["state"] in HOLD_STATES]
    for rid in items:
        for identity,unlock,cond,limit in cat.conn.execute("""SELECT g.identity,g.level,g.condition,c.limit_level FROM feature_gate g
               JOIN career c ON c.identity=g.identity WHERE g.resource_id=?""",(rid,)):
            for level in levels:
                if unlock<=level<=limit:rows.append(dict(id=rid,identity=identity,level=level,state="granted_feature",condition=cond))
    return rows

def observed(cat,rids,*,levels=range(1,21),owner=None):
    levels=set(levels);s=cat._part("access","options");result=[]
    if s is None:return result
    for rid in sorted(set(rids)):
        for row in s.execute("SELECT * FROM observation WHERE id=? ORDER BY identity,lmin,source,pointer",(rid,)):
            if (owner is None or owner==row["owner"]) and any(row["lmin"]<=lv<=row["lmax"] for lv in levels):
                result.append(dict(row))
    return result

def _attunes(rule,cl):
    tags=rule.get("reqAttuneTags",[])
    classes=[r.get("class") for r in tags if isinstance(r,dict)]
    if classes and all(isinstance(q,str) for q in classes):
        return cl.casefold() in {n.casefold() for n in classes}
    return True

def competitors(cat,rids,*,levels=range(1,21),variant=None,identities=None,definitions=None):
    """Return legally plausible replacements and their displaced budget, without an adoption probability."""
    levels=tuple(sorted(set(levels)))
    if not levels or min(levels)<1 or max(levels)>20:raise ValueError("invalid character levels")
    access=cat._part("access","options")
    if access is None:raise ValueError("resource intervention shard is absent")
    subjects={r["identity"]:dict(r) for r in cat.conn.execute("SELECT * FROM career")}
    books=defaultdict(set)
    for k,v,src,how in cat.conn.execute("SELECT * FROM shelf WHERE permission IN ('full','official_pool')"):
        books[k,v].add(src)
    native={r[0] for r in cat.conn.execute("SELECT source FROM publication WHERE native=1")}
    stock={(t,r):(start,award) for t,r,start,award in access.execute("SELECT * FROM stock")}
    result={}
    requested=set(identities) if identities is not None else set(subjects)
    wanted={key for key in requested if key in subjects and cat.admitted_identity(key)}
    definitions=definitions or {}
    def add(rid,key,v,l,source,budget,condition):
        if variant and v!=variant or l not in levels or wanted is not None and key not in wanted:return
        sig=(rid,key,v,l,source,budget,condition)
        result[sig]=dict(id=rid,identity=key,variant=v,level=l,permission=source,replaces=budget,condition=condition,adoption=None)
    budgets={(k,l):(slot,casting) for k,l,slot,casting in access.execute("SELECT * FROM role_budget")}
    def scan(rid,via=None,required_rank=0,grant_condition=""):
        from .build import flags_for
        resource=cat.get(rid);new=definitions.get(rid)
        if not resource:
            if not new:raise KeyError(("unregistered resource needs a source-qualified definition",rid))
            required={"kind","source","name"}
            if not required<=set(new):raise ValueError(("missing proposed resource description",sorted(required-set(new))))
            if not cat.conn.execute("SELECT 1 FROM publication WHERE source=?",(new["source"],)).fetchone():raise ValueError(("register the proposed publication rights first",new["source"]))
            resource={**new,"flags":pack(flags_for(new)),"activity":"current"}
        typ=resource["kind"];src=resource["source"]
        raw=access.execute("SELECT metadata FROM option_rule WHERE id=?",(rid,)).fetchone()
        rules=new if new is not None else json.loads(raw[0]) if raw else {}
        flags=json.loads(resource["flags"])
        if typ=="spell":
            if new is not None:
                owners=new.get("class_list")
                if not isinstance(owners,(list,tuple,set)) or not isinstance(new.get("level"),int):
                    raise ValueError("specify the printed spell level and class_list for a new spell")
                for (key,v),allowed in books.items():
                    s=subjects[key]
                    if wanted is not None and key not in wanted or src not in native|allowed:continue
                    core=s["class_name"] in owners
                    secrets=s["class_name"]=="Bard" and bool(set(owners)&{"Wizard","Cleric","Druid"}) and new["level"]>0
                    for l in levels:
                        rank,can_cast=budgets.get((key,l),(0,0))
                        if l<=s["limit_level"] and rank>=new["level"] and (can_cast or rank) and (core or secrets and l>=10):
                            add(rid,key,v,l,"proposed printed class list" if core else "Magical Secrets",
                                "spell acquisition or preparation; replace one legal choice","")
            for key,v,level,perm,when in cat.conn.execute("SELECT identity,variant,unlock_level,permission,condition FROM career_spell WHERE id=?",(rid,)):
                for k in levels:
                    if (level or 1)<=k<=subjects[key]["limit_level"]:
                        add(rid,key,v,k,perm,"existing spell choice, preparation or named free grant",when)
            return
        if typ in ("classFeature","subclassFeature","class","subclass","careerRule"):
            for key,gl in cat.conn.execute("SELECT identity,level FROM feature_gate WHERE resource_id=? UNION SELECT identity,1 FROM career WHERE object_id=?",(rid,rid)):
                for v in {v for k,v in books if k==key}:
                    for l in levels:
                        if gl<=l<=subjects[key]["limit_level"] and required_rank<=budgets.get((key,l),(0,0))[0]:
                            add(via or rid,key,v,l,"named feature grant through "+rid if via else "published career",
                                "fixed class/subclass commitment","satisfy action and trigger")
            return
        if typ not in ("optionalfeature","feat","race","subrace","background","item","magicvariant","baseitem","itemMastery","skill","abilityInput"):return
        for (key,v),allowed in books.items():
            s=subjects[key]
            if wanted is not None and key not in wanted:continue
            if resource["activity"]=="superseded" or src not in native|allowed:continue
            if flags.get("classOnly") and s["class_name"] not in flags["classOnly"] or not _attunes(rules,s["class_name"]):continue
            for l in levels:
                if l>s["limit_level"] or l<flags.get("minLevel",1):continue
                cond=[grant_condition] if grant_condition else [];payment="legal character creation choice";perm="printed choice"
                slot,cast=budgets.get((key,l),(0,0))
                if required_rank>slot:continue
                if rules.get("prerequisite") and all(isinstance(q,dict) and q.get("spellcasting2020") for q in rules["prerequisite"]) and not cast:continue
                if typ in ("race","subrace","background","abilityInput") and "Sidekick" in s["class_name"]:continue
                if typ=="optionalfeature" and rules.get("featureType"):
                    options=rules["featureType"]
                    pool=access.execute("SELECT selection,amount FROM option_pool WHERE identity=? AND level=? AND kind IN ("+",".join("?" for _ in options)+")",(key,l,*options)).fetchone()
                    if not pool:
                        # Some books print their only progression in prose. Only an
                        # in-family source can compete when its native selector lacks metadata.
                        if src!=s["base_source"]:continue
                        cond.append("verify printed selector access and remaining count")
                    payment=pool[0]+", one of "+str(pool[1]) if pool else "class feature selection"
                if typ in ("item","baseitem","magicvariant"):
                    payment="equipment or allocation of one item of the same rarity"
                    rarity=rules.get("rarity","");tier=1+(l>=5)+(l>=11)+(l>=17)
                    if rarity in ("common","uncommon","rare","very rare","legendary"):
                        start,award=stock[tier,rarity]
                        if not award and not start:continue
                        if not start:cond.append("conditional party award or explicitly supplied item; no ordinary starting allocation")
                    if rules.get("reqAttune"):cond.append("replace or use an available attunement slot; "+str(rules["reqAttune"]))
                    if rules.get("hold"):cond.append("one available hand")
                if typ=="feat":
                    catg=rules.get("category")
                    if catg in ("G","EB") and l<(19 if catg=="EB" else 4):continue
                    if catg=="FS":
                        if not cat.conn.execute("SELECT 1 FROM feature_gate g JOIN resource r ON r.id=g.resource_id WHERE g.identity=? AND g.level<=? AND r.name LIKE 'Fighting Style%' LIMIT 1",(key,l)).fetchone():continue
                    payment={"O":"origin feat or later legal feat choice","G":"general feat / ASI","EB":"epic boon slot","FS":"Fighting Style selection"}.get(catg,"legal feat or explicit grant")
                if typ=="itemMastery":
                    if not cat.conn.execute("SELECT 1 FROM feature_gate g JOIN resource r ON r.id=g.resource_id WHERE g.identity=? AND g.level<=? AND r.name LIKE 'Weapon Master%' LIMIT 1",(key,l)).fetchone():
                        cond.append("pay for a legal external mastery grant")
                    payment="mastered weapon and weapon choice"
                if rules.get("prerequisite"):cond.append("satisfy printed prerequisites using this build's own choices")
                add(via or rid,key,v,l,"named source grant through "+rid if via else perm,payment,"; ".join(cond))
    for rid in sorted(set(rids)):
        scan(rid)
        obj=cat.get(rid)
        if obj and obj["kind"]=="spell":
            for e in cat.dependencies(rid,reverse=True):
                if e["relation"]=="spell_grant_candidate":
                    level=re.search(r"/s([0-9])(?:/|$)",e["pointer"])
                    scan(e["source_id"],via=rid,required_rank=int(level[1]) if level else 0)
            printed=cat.conn.execute("SELECT rank FROM spell_print WHERE id=?",(rid,)).fetchone()
            if printed:
                owners={x[0].lower() for x in cat.conn.execute("SELECT class_name FROM spell_owner WHERE id=?",(rid,))}
                for donor,list_class,gate in access.execute("SELECT donor,list_class,condition FROM filter_grant WHERE spell_rank=?",(printed[0],)):
                    if list_class.lower() in owners:scan(donor,via=rid,grant_condition="one purchased spell-list choice ("+list_class+")")
    return list(result.values())
