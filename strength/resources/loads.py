"""Load the selected resources from fixed character sheets. No outcome or previous score is an input."""
from __future__ import annotations

from collections import defaultdict
from functools import lru_cache
import ast
import gzip
import json
from pathlib import Path
import sqlite3
import zlib

from . import sources
from .schema import PROFILE_SCHEMA,digest,normal,pack

FIXTURES=sources.ROOT/"tmp/published-coverage"

def parse_family(k):
    invest=k.endswith("@paid-drops")
    if invest:k=k.removesuffix("@paid-drops")
    if k.endswith(" [关联出版物]"):return k.removesuffix(" [关联出版物]"),"related",invest
    for suffix in (" [关联出版物·仅换燃烧之手]"," [仅换Flawed Reconstruction]"):
        if k.endswith(suffix):return k.removesuffix(suffix),"selective",invest
    return k,"same",invest

def sources_by_level(lv):
    # Earlier corrections used sparse packets: apply a layer only when the
    # actual identity is in its family map. Reference rows in those files are
    # counterfactual seats and must not replace the paid official sample.
    names=["parity/production","parity/selective","spell-growth","parity-residual/production",
           "parity-residual/selective","parity-residual/final/inputs/production",
           "parity-residual/final/inputs/selective","warlord-pack-316-current",
           "barbs/inputs-annotated/official"]
    return [(n,FIXTURES/n/f"level-{lv}.json.gz") for n in names if (FIXTURES/n/f"level-{lv}.json.gz").is_file()]

class Resolver:
    def __init__(self,b):
        self.b=b
        self.public={k:v for k,v in b.db.execute("SELECT name,id FROM spell_print")}
        self.ks={rid:source for rid,source in b.db.execute("SELECT id,source FROM resource")}
        path=sources.NOTES.parent/"base-class-trial/gear.py"
        parsed=ast.parse(path.read_text("utf8"))
        definition=next(n for n in parsed.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="ITEMS" for t in n.targets))
        self.gear=ast.literal_eval(definition.value)

    @lru_cache(maxsize=150000)
    def resolve(self,n,kind,scopes,book):
        if not isinstance(n,str) or not n:return None
        if kind=="gear":
            n=self.gear.get(n,n)
            for t in ("item","magicvariant","baseitem"):
                rid=self.b.lookup(n,t,preferred=(*([book] if book else []),"XDMG","AU","EFA","WoW","XPHB",*scopes,"DMG","PHB"))
                if rid:return rid
        if kind=="spell":
            for s in (*([book] if book else []),*scopes):
                if (rid:=self.b.lookup(n,"spell",s)):return rid
            return self.public.get(n)
        return self.b.lookup(n,kind,preferred=(*([book] if book else []),*scopes,"XPHB","XDMG","EFA","PHB","DMG"))

    @lru_cache(maxsize=60000)
    def experts(self,identity,cls,lv,loadout,invest):
        from cards import Card
        from characters import PublishedCard
        from .atoms import SKILL_NAMES
        s=sources.projects()[0][identity]
        c=Card(cls,lv) if s.base and cls in __import__("library").CORE else PublishedCard(cls=cls,lv=lv,key=identity,mode=loadout)
        found=set()
        for n in SKILL_NAMES:
            if c.expert("Sleight" if n=="Sleight of Hand" else n):found.add(n)
        if cls=="Bard" and invest and lv>=9:
            # Paid Fey Pact replaces Stealth with Deception unless the published subclass independently grants Stealth.
            extra={name for _,xs in c.rule("expert") for name in xs.split(",")} if hasattr(c,"rule") else set()
            if "Stealth" not in extra:found.discard("Stealth");found.add("Deception")
        return found

    def state(self,row,books,invest,identity):
        selected=defaultdict(set);unresolved=defaultdict(set)
        from .abilities import fixed_inputs,fixed_advancement
        from casting_book import grant_rows
        subject=sources.projects()[0][identity]
        src=row.get("publication",{})
        branch_names=src.get("sourceGrantedAtThisBranch")
        if branch_names is None:
            # Historical rows occasionally carry the grant but did not identify the branch.
            # These are LOOKUP keys only. A spell enters the selected set exclusively when
            # the caller supplies it from the actual paid learned/prepared list below.
            from casting_book import branches
            branch_names={n for branch in branches(subject) for lv,how,n in grant_rows(identity,branch)
                          if lv<=row['level'] and how in ("always","free","list","onceSlot")} if subject.mapped else ()
        named_book={n:subject.book for n in branch_names} if subject.mapped else {}
        def save(st,n,k="spell",book=""):
            if not n or not isinstance(n,str):return
            if k=="spell" and n in named_book:book=named_book[n]
            rid=self.resolve(n,k,books,book)
            if rid:selected[st].add(rid)
            else:unresolved[st].add(n)
        src=row.get("publication",{});cantrips=src.get("cantrip",[])
        for n in row.get("known",()):save("known",n)
        for n in row.get("releasable",()):save("prepared",n)
        for n in row.get("free",()):save("once",n)
        for n in row.get("ritual",()):save("ritual",n)
        for n in row.get("arcanum",()):save("learned",n)
        for n in cantrips:save("cantrip",n)
        for n in row.get("shortBook",()):save("short_rest_alternative",n)
        for n in row.get("longBook",()):save("long_rest_alternative",n)
        for n in row.get("flex",()):save("repreparable",n)
        for n in src.get("innateKnown",()):save("fixed_sheet_spell",n)
        if row.get("cls")=="Wizard":
            # Both sets are actual members of this wizard's book, whereas the
            # selectable class list for another prepared caster is broader.
            for n in [*row.get("shortBook",()),*row.get("longBook",()),*row.get("releasable",())]:save("learned",n)
        for n in row.get("trained",()):
            if n=="Tools":continue  # Source fixture combines tool uses, with no individual tool named.
            save("trained","Sleight of Hand" if n=="Sleight" else n,"skill")
        from .atoms import SKILL_NAMES
        trainings={"Sleight of Hand" if x=="Sleight" else x for x in row.get("trained",())}
        loadout=src.get("loadout",row.get("mode",""))
        for n in self.experts(identity,row["cls"],row["level"],loadout,invest)&trainings:save("expertise",n,"skill")
        if row["cls"]=="Bard" and row["level"]>=2:
            for n in set(SKILL_NAMES)-trainings:save("half_proficiency_on_untrained_check",n,"skill")
        for n in row.get("mastery",()):
            # The older trial field contains Spell Mastery, Whispers of the Grave
            # and Book of Ancient Secrets. It is unrelated to weapon mastery.
            if isinstance(n,str):save("spell_mastery_or_invocation",n)
        for n in row.get("gear",()):save("carried",n,"gear")
        parity=src.get("parity",{})
        for field,state in (("disciplines","learned"),("curses","learned"),("formulas","learned"),
                         ("mutagens","chosen_mutagens"),("mutagensPreActive","started_with_mutagen"),
                         ("paidBoons","learned"),("grantedBoons","granted_passive")):
            for n in parity.get(field,()):
                orig=n
                if isinstance(n,str):n=n.removesuffix(" (Passive)")
                if isinstance(n,str):
                    if self.resolve(n,"optionalfeature",books,subject.source):save(state,n,"optionalfeature",subject.source)
                    else:save(state,orig,"optionalfeature",subject.source)
        if parity.get("ninth"):save("learned",parity["ninth"])
        style=parity.get("style") or src.get("warlordPack",{}).get("style")
        if isinstance(style,str) and style:
            if self.resolve(style,"feat",books,"XPHB"):save("fighting_style",style,"feat","XPHB")
            else:save("fighting_style",style,"optionalfeature")
        for typ in parity.get("rites",()):
            # The source records the damage type for each actual rite selection.
            n={"fire":"Rite of the Flame","cold":"Rite of the Frozen","lightning":"Rite of the Storm",
              "psychic":"Rite of the Oracle","necrotic":"Rite of the Dead","thunder":"Rite of the Roar"}.get(typ)
            if n:save("learned",n,"optionalfeature",subject.source)
        item=src.get("equipment")
        if isinstance(item,dict) and item.get("name"):
            save("companion_equipped" if item.get("holder") in ("hound","companion") else "equipped",item["name"],"gear",item.get("book",""))
        for w in src.get("weapon",()):
            if isinstance(w,dict) and w.get("name"):
                save("weapon_loadout_option",w["name"],"gear")
                if isinstance(w.get("mastery"),str) and w["mastery"]:
                    save("mastered",w["mastery"].split("|")[0],"itemMastery","XPHB")
        for f,book in ((src.get("feat"),src.get("source","")),(src.get("warlordPack",{}).get("feat"),"KibblesWarlordPlayerPack"),
                       (row.get("officialPaidFeat") or row.get("paidFeat"),"DnDBeyondDrops")):
            nm=f.get("name","") if isinstance(f,dict) else f
            if nm:save("learned",nm,"feat",book)
        if row.get("stored"):save("stowed",row["stored"])
        sep=lambda d:{k:sorted(v) for k,v in sorted(d.items()) if v}
        # Legacy numeric HP/AC/attack/DPR and old ranks are deliberately absent.
        # A capacity is a payment constraint, not a ranked numerical feature.
        limits={"prepared_spells":row.get("prepCapacity"),"native_slots_by_rank":row.get("slots",[])}
        short=row.get("short","")
        origin=fixed_inputs(row.get("cls",""),loadout,src.get("warlordPack",{}).get("presence",""),short)
        feat=src.get("warlordPack",{}).get("feat") or src.get("feat") or ("Evocation Adept" if row.get("evocation") else "")
        if isinstance(feat,dict):feat=feat.get("name","")
        progression=fixed_advancement(row["cls"],row["level"],loadout,short,src.get("warlordPack",{}).get("presence",""),feat,row.get("paidFeat",""))
        return {"selection":sep(selected),"unresolved":sep(unresolved),"budgets":limits,"origin_inputs":origin,
                "advancement_choices":progression,"tool_training_unspecified":"Tools" in row.get("trained",()),
                "loadout":src.get("loadout",row.get("mode","")),"investment":"paid Drops route" if invest else "original card"}

def profiles(b,*,input_source='rules',levels=range(1,21),identities=None,register=True):
    from .build import sql
    import characters  # Initialise the published fixed-card imports and their pinned base formulas.
    from books import optional_shelves
    from dpr.resource_matrix import model
    ss,_=sources.projects()
    resolver=Resolver(b)
    if input_source not in ('rules','archived'):raise ValueError('unknown profile source')
    # The selective path consumes a real spell exchange but has the same shelf rights.
    gun="Gunslinger/Spellslinger/ValdaGunslinger"
    if register:
        b.db.execute("INSERT OR IGNORE INTO shelf SELECT identity,'selective',source,permission FROM shelf WHERE identity=? AND variant='related'",(gun,))
        b.db.execute("INSERT OR IGNORE INTO career_spell SELECT identity,'selective',id,permission,unlock_level,condition FROM career_spell WHERE identity=? AND variant='related'",(gun,))
    for lv in levels:
        filename=f"resource-profiles-L{lv:02d}.sqlite3";c=sql(b.folder/filename,PROFILE_SCHEMA)
        c.execute("PRAGMA foreign_keys=ON")
        if register:b.db.execute("INSERT INTO shard VALUES('profiles',?,?)",(str(lv),filename))
        try:
            assignments={}
            for group,path in (sources_by_level(lv) if input_source=='archived' else ()):
                d=json.loads(gzip.decompress(path.read_bytes()))
                for fam in d["families"]:
                    key,variant,paid=parse_family(fam);s=ss.get(key)
                    if not s or lv>s.limit:continue
                    if group=="barbs/inputs-annotated/official" and s.group not in ("官方","EGW对照","Plane Shift 出版对照"):continue
                    if group not in ("parity/production","barbs/inputs-annotated/official") and (s.base and key in model.CLASSES):continue
                    if group.startswith("warlord-") and s.cls!="Warlord":continue
                    if group.endswith("selective") and variant!="selective":continue
                    if not b.db.execute("SELECT 1 FROM shelf WHERE identity=? AND variant=? LIMIT 1",(key,variant)).fetchone():continue
                    assignments[key,variant,paid]=(group,path,fam)
            files=defaultdict(list)
            for (k,v,paid),(group,p,fam) in assignments.items():files[p].append((k,v,paid,group,fam))
            saved_sets=set()
            dictionaries=defaultdict(dict)
            def integer(table,column,text):
                pool=dictionaries[table]
                if text not in pool:
                    pool[text]=c.execute(f"INSERT INTO {table}({column}) VALUES(?)",(text,)).lastrowid
                return pool[text]
            def store(k,variant,label,state,origin):
                blob=pack(state).encode("utf8");h=digest(blob)
                if h not in saved_sets:
                    c.execute("INSERT INTO state_set VALUES(?,?)",(h,zlib.compress(blob,3)));saved_sets.add(h)
                    n=integer("local_state","hash",h)
                    c.executemany("INSERT OR IGNORE INTO state_member VALUES(?,?,?)",
                       ((integer("local_resource","id",rid),integer("local_relation","state",ty),n) for ty,ls in state["selection"].items() for rid in ls))
                return c.execute("INSERT INTO profile(identity,variant,level,profile,state_hash,provenance) VALUES(?,?,?,?,?,?)",(k,variant,lv,label,h,origin)).lastrowid
            if input_source=='rules':
                from .cold_cards import write_level
                write_level(b,c,resolver,ss,lv,store,integer,identities=identities)
            for path,roles in files.items():
                raw=path.read_bytes();data=json.loads(gzip.decompress(raw))
                rel=sources.reldoc(path);filehash=digest(raw);b.file(rel,"fixed input choices; no scores imported",filehash)
                for key,variant,paid,group,fam in roles:
                    subject=ss[key]
                    books=tuple([subject.book,*sorted(optional_shelves(subject,variant!="same")-{subject.book})]) if not subject.mapped else tuple(sorted(optional_shelves(subject)))
                    branch="paid" if paid else "ordinary";seen={};incidence=[]
                    for wi,window in enumerate(data["families"][fam]):
                        for gi,stocks in enumerate(window):
                            for ai,(indices,mass) in enumerate(stocks):
                                for mi,i in enumerate(indices):
                                    label=branch+"."+str(i)
                                    if i not in seen:
                                        state=resolver.state(data["profiles"][i],books,paid,key)
                                        seen[i]=store(key,variant,label,state,rel+f"#/profiles/{i}")
                                    # Paid and ordinary are independently selected configurations.
                                    # Their masses within each distribution remain exactly as archived.
                                    incidence.append((seen[i],wi,gi,2*ai+int(paid),mi,integer("local_mass","literal",str(mass))))
                    c.executemany("INSERT INTO incidence VALUES(?,?,?,?,?,?)",incidence)
            for ref in ("EldritchKnight","ValorTurret"):
                if identities is not None and ref not in identities:continue
                if ref=="EldritchKnight":
                    opts=c.execute("SELECT profile,state_hash,provenance FROM profile WHERE identity=? AND level=? AND variant='same'",("Fighter/Eldritch Knight/XPHB",lv)).fetchall()
                    c.executemany("INSERT INTO profile(identity,variant,level,profile,state_hash,provenance) VALUES(?,?,?,?,?,?)",((ref,"same",lv,*x) for x in opts))
                    c.execute("""INSERT INTO incidence SELECT dest.n,i.window,i.stock,i.candidate,i.member,i.mass FROM incidence i
                                 JOIN profile src ON src.n=i.n JOIN profile dest ON dest.identity=? AND dest.level=src.level AND dest.variant=src.variant AND dest.profile=src.profile
                                 WHERE src.identity=? AND src.level=?""",(ref,"Fighter/Eldritch Knight/XPHB",lv))
                else:
                    picks=[x[0] for x in b.db.execute("SELECT id FROM career_spell WHERE identity=? AND unlock_level<=? ORDER BY id",(ref,lv))]
                    state={"selection":{"learned":picks},"unresolved":{},"investment":"published reference build",
                          "budgets":{"native_slots_by_rank":[model.slots(ref,lv).count(n) for n in range(1,10)]},"class_levels":model.turret_levels(lv)}
                    store(ref,"same","reference",state,"dpr/resource_matrix/model.py#turret_levels+knows")
            c.commit()
        finally:c.close()
