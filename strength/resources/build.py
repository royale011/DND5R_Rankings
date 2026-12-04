"""Build a fresh immutable generation before publishing its validated SQLite shards."""
from __future__ import annotations

from collections import Counter,defaultdict
from functools import lru_cache
from itertools import chain
from pathlib import Path
import json
import os
import re
import sqlite3
import tempfile

from . import sources
from .atoms import model_objects,operands,subtrees
from .schema import VERSION,SCHEMA,RULE_SCHEMA,digest,normal,pack,resource_id

def sql(path,schema):
    c=sqlite3.connect(path)
    c.execute("PRAGMA journal_mode=DELETE")
    c.execute("PRAGMA synchronous=NORMAL")
    c.executescript(schema)
    return c

def flags_for(r):
    flags={}
    # Only a necessary condition shared by every OR-arm can close a gate categorically.
    req=r.get("prerequisite")
    if req and isinstance(req,list):
        levels=[];classes=[]
        for q in req:
            x=q.get("level",0) if isinstance(q,dict) else 0
            if isinstance(x,dict):
                levels.append(x.get("level",0))
                cls=x.get("class",{});classes.append(cls.get("name") if isinstance(cls,dict) else None)
            else:levels.append(x if isinstance(x,int) else 0);classes.append(None)
        if min(levels)>0:flags["minLevel"]=min(levels)
        if all(classes):flags["classOnly"]=sorted(set(classes))
    if r.get("source")=="KibblesWarlordPlayerPack" and r.get("requiresHeldInHand"):
        flags["classOnly"]=["Warlord"]
    if r.get("reprintedAs"):flags["reprintedAs"]=r["reprintedAs"]
    if r.get("_copy"):flags["inherits"]=r["_copy"].get("source",r.get("source"))+"|"+r["_copy"].get("name","")
    return flags

def ordered_aliases(r):
    names=r.get("alias",[])
    for v in (names if isinstance(names,list) else [names]):
        if isinstance(v,str) and v.strip():yield normal(v),"printed alias"
    if (z:=r.get("shortName")) and isinstance(z,str):yield normal(z),"printed short name"

class Builder:
    def __init__(self,folder):
        self.folder=folder
        self.db=sql(folder/"resource-index.sqlite3",SCHEMA)
        self.parts={};self.entries={};self.byname=defaultdict(set);self.fingerprints={};self.origins={}
        self.publications=sources.publication_titles()
        self.references=[];self.inputs={}

    def pub(self,src,group):
        if src in self.origins:return
        category=group
        if src=="DnDBeyondDrops":category="native"
        elif src.upper().startswith(("XUA","UA")):category="ua"
        elif src in ("PSA","PSD","PSI","PSK","PSX","PSZ","TDCSR"):category="setting-specific"
        self.origins[src]=category
        self.db.execute("INSERT INTO publication VALUES(?,?,?,?)",
                        (src,category,self.publications.get(src,src),int(category in ("native","model"))))

    def file(self,path,origin,sha=None):
        if path not in self.inputs:
            h=sha or digest((sources.ROOT/path).read_bytes())
            self.inputs[path]=h
            self.db.execute("INSERT INTO input_file VALUES(?,?,?,?)",(path,h,sources.version(path),origin))

    def rules(self,kind):
        if kind not in self.parts:
            fn="resource-rules-"+re.sub(r"[^a-z0-9-]+","-",kind.lower())+".sqlite3"
            self.parts[kind]=sql(self.folder/fn,RULE_SCHEMA)
            self.db.execute("INSERT INTO shard VALUES('rules',?,?)",(kind,fn))
        return self.parts[kind]

    def add(self,origin,source,kind,r,path,ptr,*,force_qualifier=None,attestation=None):
        self.pub(source,origin);self.file(path,origin)
        name=r.get("name") or r.get("abbreviation")
        qualifier=sources.qualify(kind,r) if force_qualifier is None else force_qualifier
        rid=resource_id(kind,source,name,qualifier);h=digest(r)
        raw_hash=attestation or h
        if origin=="model" or source=="KibblesWarlordPlayerPack" and path.startswith("docs/"):
            raw_hash=digest(sources.at_pointer(sources.fetch(sources.ROOT/path),ptr))
        if rid in self.entries:
            self.db.execute("INSERT OR IGNORE INTO attestation VALUES(?,?,?,?)",(rid,path,ptr,raw_hash))
            if self.entries[rid]!=h:
                # Same identity reprinted in a second data file. Keep its full original
                # fingerprint as a separate attestation; ownership and printed edition do not change.
                self.references.append((rid,"alternate_copy",name,source,kind,ptr))
            return rid
        self.entries[rid]=h
        self.byname[(kind,normal(name),source.casefold())].add(rid)
        self.byname[(kind,normal(name),"")].add(rid)
        if r.get("shortName"):
            self.byname[(kind,normal(r["shortName"]),source.casefold())].add(rid)
        self.fingerprints.setdefault(h,rid)
        flag=flags_for(r)
        if raw_hash!=h:flag["compiledHash"]=h
        state="superseded" if sources.contains(name,source,kind) or r.get("reprintedAs") else "current"
        layer="derived" if kind=="derivedRule" else "rule" if kind in sources.RULE_TYPES or kind=="proficiencyMode" else "choice"
        owner="target" if kind=="monster" else "object" if kind in ("item","baseitem","magicvariant","itemGroup","vehicle","vehicleUpgrade") else "actor"
        self.db.execute("INSERT INTO resource VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(rid,kind,source,name,qualifier,layer,owner,state,
                        path+'#'+ptr,raw_hash,path,ptr,str(r["page"]) if "page" in r else None,pack(flag)))
        self.db.execute("INSERT INTO attestation VALUES(?,?,?,?)",(rid,path,ptr,raw_hash))
        self.db.executemany("INSERT OR IGNORE INTO alias VALUES(?,?,?)",
             [(normal(name),rid,"name"),*((n,rid,reason) for n,reason in ordered_aliases(r))])
        values,formulas,selectors,budgets=operands(kind,rid,r)
        rules=self.rules(kind)
        rules.executemany("INSERT INTO coordinate VALUES(?,?,?,?,?,?,?,?,?,?)",values)
        rules.executemany("INSERT INTO formula VALUES(?,?,?,?,?,?,?)",formulas)
        self.db.executemany("INSERT INTO selector VALUES(?,?,?,?,?,?,?)",selectors)
        self.db.executemany("INSERT INTO budget VALUES(?,?,?,?,?,?,?)",budgets)
        self.refs(rid,kind,source,r)
        return rid

    def refs(self,rid,kind,source,r):
        def add(rel,typ,value,ptr,default=""):
            if not isinstance(value,str):return
            fields=value.split("#",1)[0].split("|");name=fields[0];src=fields[1] if len(fields)>1 and fields[1] else default
            if name:self.references.append((rid,rel,name,src,typ,ptr))
        if isinstance((r2:=r.get("_copy")),dict):
            ref={**r,**r2}
            target=resource_id(kind,r2.get("source",source),r2.get("name",""),sources.qualify(kind,ref))
            self.references.append((rid,"inherits",target,"","exact","/_copy"))
        for i,s in enumerate(r.get("reprintedAs",())):
            val=s if isinstance(s,str) else s.get("uid","") if isinstance(s,dict) else ""
            typ=s.get("tag",kind) if isinstance(s,dict) else kind;typ="optionalfeature" if typ=="optfeature" else typ
            q=val.split("|")
            if typ=="subclass" and len(q)==4:
                target=resource_id(typ,q[3],q[0],q[1]+"|"+q[2])
                self.references.append((rid,"reprinted_by",target,"","exact",f"/reprintedAs/{i}"))
            else:add("reprinted_by",typ,val,f"/reprintedAs/{i}",source)
        for i,m in enumerate(r.get("mastery",())):add("weapon_mastery","itemMastery",m,f"/mastery/{i}","XPHB")
        if kind=="subrace" and r.get("raceName"):add("parent_species","race",r["raceName"]+"|"+r.get("raceSource",source),"/raceName")
        if kind in ("classFeature","subclass","subclassFeature") and r.get("className"):
            add("class_owner","class",r["className"]+"|"+r.get("classSource","PHB"),"/className")
        for ptr,value in subtrees({k:r[k] for k in ("entries","additionalSpells","feats","prerequisite") if k in r},""):
            if isinstance(value,str):
                for match in re.finditer(r"\{@(spell|item|feat|skill|condition|creature|optfeature|action|variantrule) ([^{}]+)\}",value):
                    tag={"creature":"monster","optfeature":"optionalfeature"}.get(match[1],match[1])
                    add("mentions",tag,match[2],ptr)
                if (re.search(r"/(?:prepared|known|innate|expanded)/",ptr) and not any(k in ptr for k in ("/ability","/resourceName","/choose","/all")) and
                        "/" not in value and "=" not in value and len(value)<=95):
                    add("spell_grant_candidate","spell",value,ptr)
            elif value is True and ptr.startswith("/feats/"):
                name=ptr.rsplit("/",1)[-1]
                if ";" in name and "|" in name:name=name.split(";",1)[0]+"|"+name.rsplit("|",1)[-1]
                add("feat_grant","feat",name,ptr)

    def lookup(self,name,kind,source=None,*,preferred=()):
        if not name:return None
        if source:
            group=self.byname.get((kind,normal(name),source.casefold()),set())
            return min(group) if len(group)==1 else None
        for b in preferred:
            ans=self.lookup(name,kind,b)
            if ans:return ans
        args=self.byname.get((kind,normal(name),""),set())
        return next(iter(args)) if len(args)==1 else None

    def links(self):
        edges=[];unknown=[]
        for rid,rel,name,src,kind,ptr in self.references:
            if rel=="alternate_copy":continue
            preferred=("XPHB","XDMG","XMM","EFA","PHB","DMG","MM")
            target=(name if name in self.entries else None) if kind=="exact" else self.lookup(name,kind,src,preferred=preferred)
            if not target and kind=="item":
                target=next((x for q in ("baseitem","magicvariant","itemGroup") if (x:=self.lookup(name,q,src,preferred=preferred))),None)
            if not target and kind=="condition":target=self.lookup(name,"status",src,preferred=preferred)
            if target:edges.append((rid,target,rel,ptr))
            else:unknown.append((rid,rel,kind+"|"+name+"|"+src,ptr))
        self.db.executemany("INSERT OR IGNORE INTO dependency VALUES(?,?,?,?)",edges)
        self.db.executemany("INSERT OR IGNORE INTO unresolved_reference VALUES(?,?,?,?)",unknown)
        # Choices point into formulas; formulas point at their actual input resources.
        ids={n:self.lookup(n,"derivedRule","MODEL") for n in ("Final ability score","Ability modifier","Proficiency bonus","Skill check modifier",
                 "Armor class","Weapon attack modifier","Spell save DC","Maximum hit points","Damage roll")}
        ed=[("Ability modifier","Final ability score"),("Skill check modifier","Ability modifier"),("Skill check modifier","Proficiency bonus"),
            ("Armor class","Ability modifier"),("Weapon attack modifier","Ability modifier"),("Weapon attack modifier","Proficiency bonus"),
            ("Spell save DC","Ability modifier"),("Spell save DC","Proficiency bonus"),("Maximum hit points","Ability modifier"),
            ("Damage roll","Weapon attack modifier")]
        for dest,src in ed:edges=[(ids[dest],ids[src],"formula_input","/inputs")];self.db.executemany("INSERT OR IGNORE INTO dependency VALUES(?,?,?,?)",edges)
        for rid,kind in self.db.execute("SELECT id,kind FROM resource WHERE kind in ('abilityInput','proficiencyMode')"):
            dest=ids["Final ability score"] if kind=="abilityInput" else ids["Skill check modifier"]
            self.db.execute("INSERT OR IGNORE INTO dependency VALUES(?,?,?,?)",(dest,rid,"formula_input","/inputs"))

    def translations(self):
        # Match licenses and original-language identity first; the translation only supplies an alias.
        paths=[p for p in self.inputs if p.startswith("5etools-src/data/")]
        for rel in paths:
            p=sources.ROOT/rel.replace("5etools-src/","5etools-cn/",1)
            if not p.is_file() or not p.suffix==".json":continue
            data=sources.fetch(p);local=sources.reldoc(p)
            for typ,rows in data.items():
                if typ not in sources.PLAYER_TYPES or not isinstance(rows,list):continue
                for i,r in enumerate(rows):
                    if not isinstance(r,dict) or not r.get("ENG_name") or not r.get("name") or r["ENG_name"]==r["name"]:continue
                    src=sources.base_source(r)
                    if not src:continue
                    q={k.removeprefix("ENG_"):v for k,v in r.items() if k.startswith("ENG_")}
                    rid=resource_id(typ,src,r["ENG_name"],sources.qualify(typ,{**r,**q}))
                    if rid not in self.entries:rid=self.lookup(r["ENG_name"],typ,src)
                    if not rid:continue
                    self.file(local,"localized alias only")
                    alias=normal(r["name"])
                    self.db.execute("INSERT OR IGNORE INTO alias VALUES(?,?,?)",(alias,rid,"published mirror Chinese alias"))
                    self.db.execute("INSERT OR IGNORE INTO alias_evidence VALUES(?,?,?,?)",(rid,alias,local,f"/{typ}/{i}/name"))

def build(output_dir:Path, *, input_source='rules', identity_file=None, pairs_file=None, approved_file=None,workers=1):
    kwargs=dict(input_source=input_source,identity_file=identity_file,pairs_file=pairs_file,approved_file=approved_file,workers=workers)
    if input_source!='rules':return _build(output_dir,**kwargs)
    # Source mode has no circular dependency on a prior scored release. Separate
    # search-only historical labels are never handed to the damage ranking roster.
    from .environment import source_only
    with source_only(identity_file):return _build(output_dir,**kwargs)

def _build(output_dir:Path, *, input_source='rules', identity_file=None, pairs_file=None, approved_file=None,workers=1):
    from .careers import careers
    from .loads import profiles
    from .interventions import write_access
    from .verify import verify
    output_dir=Path(output_dir);output_dir.mkdir(parents=True,exist_ok=True)
    core_files=('__init__.py','abilities.py','atoms.py','build.py','careers.py','catalog.py','channel_options.py',
                'cold_cards.py','interventions.py','loads.py','public_scope.py','scope_inputs.py','registry_source.py','parallel_profiles.py',
                'environment.py','input_record.py','schema.py','sources.py','verify.py')
    def core_hashes():
        paths=(Path(__file__).with_name(name) for name in core_files)
        return {p.relative_to(sources.ROOT).as_posix():digest(p.read_bytes()) for p in paths}
    code_before=core_hashes()
    with tempfile.TemporaryDirectory(prefix=".resource-stage-",dir=output_dir) as td:
        stage=Path(td);b=Builder(stage)
        try:
            sources.projects()
            for name in ("strength/damage/rebuild-labels.json","strength/damage/rebuild-seed.json","strength/resources/archival-labels.json","docs/work-notes/base-class-trial/cards.py","docs/work-notes/base-class-trial/gear.py",
                         "docs/work-notes/published-coverage/physiology.py","docs/work-notes/published-coverage/warlord_pack.py",
                         "docs/work-notes/published-coverage/library.py","docs/work-notes/published-coverage/character_spells.py",
                         "docs/work-notes/published-coverage/casting_book.py","docs/work-notes/published-coverage/books.py","dpr/published_sources.py"):
                b.file(name,"selection corpus or published-identity extraction")
            for event in chain(sources.resource_records(),sources.errata_and_extras(),model_objects()):
                b.add(*event)
            careers(b)
            b.links()
            from .channel_options import install as install_nested_channels
            install_nested_channels(b.db)
            b.translations()
            for part in b.parts.values():part.commit();part.close()
            b.parts.clear()
            if input_source=='rules':
                from .public_scope import main as scope
                from .registry_source import generate
                generated_a,generated_b=generate(stage/'.derived-scope')
                decisions=scope(stage,identity_file=identity_file or generated_a,pairs_file=pairs_file or generated_b,approved_file=approved_file)
                b.admitted=frozenset(r['identity'] for r in decisions if r['status']=='included')
                if not b.admitted.issubset(sources.projects()[0]):
                    raise ValueError(('approved printed careers do not yet have a matching rule object',sorted(b.admitted-set(sources.projects()[0]))))
                for src in ('strength/resources/cold_cards.py','strength/resources/abilities.py','docs/work-notes/published-coverage/prepare.py',
                            'docs/work-notes/published-coverage/spell_growth.py','docs/work-notes/published-coverage/parity_profiles.py',
                            'docs/work-notes/published-coverage/warlord_pack_cards.py','docs/work-notes/published-coverage/barbs_profiles.py',
                            'docs/work-notes/tier-adventure-days/trial/inputs.py','docs/work-notes/published-coverage/valda_selective.py','strength/resources/edition-permissions.json'):
                    b.file(src,'Fixed character choice policy or source-dependent constructor')
            extra_inputs={}
            if input_source=='rules':
                from .parallel_profiles import regions
                extra_inputs=regions(b,workers,[x for x in (identity_file,pairs_file,approved_file) if x])
            else:profiles(b,input_source=input_source)
            write_access(b)
            b.db.commit()
            stats={t:b.db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("resource","publication","input_file","career","career_spell","feature_gate","selector","budget","dependency","unresolved_reference")}
        finally:
            for part in b.parts.values():part.close()
            b.db.close()
        files={f.name:digest(f.read_bytes()) for f in sorted(stage.glob("resource*.sqlite3"))}
        code=core_hashes()
        if code_before!=code:raise ValueError('Resource construction code changed during this generation; the live edition remains untouched.')
        receipt={"schema":VERSION,"sources":sources.revisions(),"builder":code,"files":files,"counts":stats,"profile_input_source":input_source}
        (stage/"resource-manifest.json").write_text(json.dumps(receipt,sort_keys=True,indent=2,ensure_ascii=False)+"\n","utf8")
        if extra_inputs:
            (output_dir/'resource-worker-inputs.json').write_text(json.dumps(extra_inputs,ensure_ascii=False,sort_keys=True)+'\n','utf8')
        verify(stage)
        # The manifest is the publication boundary. All consumers can verify the file set before using it.
        for n in files:os.replace(stage/n,output_dir/n)
        for f in sorted(stage.glob('public-scope*')):os.replace(f,output_dir/f.name)
        os.replace(stage/"resource-manifest.json",output_dir/"resource-manifest.json")
    return receipt
