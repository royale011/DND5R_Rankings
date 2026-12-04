"""Publication rights, spell gates, real class-feature advancement and reference builds."""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path
import re

from . import sources
from .schema import digest,normal,pack,resource_id

def careers(b):
    population,_=sources.projects()
    from books import optional_shelves,scope,paired_shelves
    from casting_book import base_subject,branches,grant_rows,mapped_level,slots,top
    from character_spells import spell_shelf,db as spell_db
    from dpr.resource_matrix import model
    chosen=model.spell_data()
    for name,(row,owners) in chosen.items():
        rid=b.lookup(name,"spell",row["source"])
        if not rid:raise KeyError(("official spell missing",name,row["source"]))
        b.db.execute("INSERT INTO spell_print VALUES(?,?,?)",(name,rid,row["level"]))
        b.db.executemany("INSERT OR IGNORE INTO spell_owner VALUES(?,?,?,?)",
            ((rid,cls,row["source"],"official class list") for cls in sorted(owners)))
    def subject_id(s):
        kind="class" if s.base else "subclass";o=s.obj
        if not s.mapped:
            match=b.fingerprints.get(digest(o))
            if match is not None:return match
            guess=resource_id(kind,s.source,s.name,sources.qualify(kind,o))
            if guess in b.entries:return guess
            for attr in (o.get("name"),s.name,o.get("shortName")):
                rid=b.lookup(attr,kind,s.source)
                if rid:return rid
        # Mapped domains are a qualified application of the one published
        # Theurgy feature. The shared original remains itself a distinct source.
        if s.mapped:
            hit=b.lookup("Theurgy","subclass","UAWizardRevisited")
            if hit:return hit
        path=sources.reldoc(s.path)
        b.pub(s.source,"ua" if "UA" in s.group else "partner")
        return b.add(b.origins[s.source],s.source,"careerRule",
            {"name":s.name,"source":s.source,"printedSource":o,"derivedBinding":s.key},path,"",
            force_qualifier=s.key,attestation=digest(s.path.read_bytes()))
    def feature_item(s,g,row):
        rr=b.fingerprints.get(digest(row))
        if rr:return rr
        kind="subclassFeature" if row.get("subclassShortName") or not s.base else "classFeature"
        src=row.get("source") or s.source
        qq=resource_id(kind,src,row["name"],sources.qualify(kind,row))
        if qq in b.entries:return qq
        rid=b.lookup(row["name"],kind,src)
        if rid:return rid
        # The Chinese legacy custody record and the separately verified author's
        # print are the only fallbacks. Mark the per-feature identity explicitly.
        path=sources.reldoc(s.path)
        ptr=""
        return b.add(b.origins.get(src,"ua" if "UA" in s.group else "partner"),src,kind,
                     {**row,"source":src,"className":s.cls,"level":g},path,ptr,
                     force_qualifier=s.key+"|"+str(g),attestation=digest(s.path.read_bytes()))
    known_ids={k:subject_id(s) for k,s in population.items()}
    qualified=set()
    for k,s in sorted(population.items()):
        label="ua" if "UA" in s.group or "中文" in s.group else "official" if s.group in ("官方","EGW对照","TCE 协力者") else "partner"
        b.db.execute("INSERT INTO career VALUES(?,?,?,?,?,?,?,?,?)",
                  (k,s.cls,s.name,s.source,s.group,s.limit,known_ids[k],label,"ranked"))
        feat=[]
        owner=base_subject(s.cls)
        for who in ([s] if s.base else [owner,s]):
            for raw,ref in who.features:
                gate=mapped_level(who,raw,ref["name"])
                if not isinstance(gate,int) or gate<1 or gate>s.limit:continue
                feat_id=feature_item(who,raw,ref)
                cond="mapped domain; acquire through the Theurgy feature" if who.mapped else ""
                feat.append((k,gate,feat_id,cond))
                b.db.execute("INSERT OR IGNORE INTO dependency VALUES(?,?,?,?)",(known_ids[k],feat_id,"career_feature_gate",str(gate)))
        b.db.executemany("INSERT OR IGNORE INTO feature_gate VALUES(?,?,?,?)",feat)
        for linked in paired_shelves(s):
            variant="related" if linked else "same"
            for src in optional_shelves(s,linked):
                b.pub(src,"ua" if src.upper().startswith(("UA","XUA")) else "partner")
                b.db.execute("INSERT OR IGNORE INTO shelf VALUES(?,?,?,?)",(k,variant,src,"full"))
            for src in scope(s,linked)-optional_shelves(s,linked):
                b.pub(src,"ua" if src.upper().startswith(("UA","XUA")) else "partner")
                b.db.execute("INSERT OR IGNORE INTO shelf VALUES(?,?,?,?)",(k,variant,src,"named_grants_only" if s.mapped else "chassis_only"))
            modes=("healer","prodigy","mage") if s.cls=="Spellcaster Sidekick" else ("",)
            for mode in modes:
                cands=spell_shelf(k,mode,linked);grants=spell_db(k,linked)
                valid={}
                # Base casters with independent high-rank acquisitions do not get
                # general-purpose level 6–9 slots from these permissions.
                for lv in range(1,s.limit+1):
                    pool=slots(k,lv,mode)
                    if s.cls in model.CLASSES:
                        cap=max(model.slots(s.cls,lv),default=0)
                        if s.cls in ("Fighter","Rogue"):cap=max(cap,top(pool) if s.base or lv>=3 else 0)
                    else:cap=top(pool)
                    if cap:valid.setdefault(0,lv)
                    for rank in range(1,cap+1):valid.setdefault(rank,lv)
                planned=[]
                for name,r in cands.items():
                    n=r["level"];rid=b.lookup(name,"spell",r["source"])
                    if not rid:continue
                    first=valid.get(n);cond=("subclass of spellcaster sidekick: "+mode) if mode else ""
                    if n>=6 and (s.cls in ("Apothecary","Warlock") or s.cls=='Psion' and valid.get(n) is None):
                        first={6:11,7:13,8:15,9:17}[n]
                        if s.cls=="Warlock":cond=(cond+"; " if cond else "")+"choose a separate Mystic Arcanum of this rank"
                        elif s.cls=="Apothecary":cond=(cond+"; " if cond else "")+"choose a Greater Formula of this rank"
                        else:cond=(cond+"; " if cond else "")+"psionic upper-rank choice; verify discipline and expenditure"
                    if first is None or first>s.limit:continue
                    planned.append((k,variant,rid,"class_list",first,cond))
                if s.cls=="Bard" and s.limit>=10:
                    for name,(r,owners) in chosen.items():
                        if r["level"]<=0 or not owners & {"Wizard","Druid","Cleric"} or name in cands:continue
                        gate=valid.get(r["level"])
                        if gate is not None:planned.append((k,variant,b.lookup(name,"spell",r["source"]),"magical_secrets",max(10,gate),"learn or replace one spell using an acquisition"))
                for branch in branches(s):
                    for lv,how,n in grant_rows(k,branch):
                        r=grants.get(n)
                        if r is None or lv>s.limit:continue
                        rid=b.lookup(n,"spell",r["source"])
                        if not rid:continue
                        condition=("branch "+branch if branch else "")
                        if s.mapped:condition=(condition+"; " if condition else "")+"use an actual Theurgy spellbook acquisition; domain-list ordering applies"
                        planned.append((k,variant,rid,how,lv,condition))
                b.db.executemany("INSERT OR IGNORE INTO career_spell VALUES(?,?,?,?,?,?)",planned)
    for k,base in (("EldritchKnight","Fighter/Eldritch Knight/XPHB"),("ValorTurret","Bard/College of Valor/XPHB")):
        # These are construction controls, not additional official subclasses.
        if base not in population:raise ValueError(("missing reference chassis",base))
        s=population[base]
        b.db.execute("INSERT INTO career VALUES(?,?,?,?,?,?,?,?,?)",(k,s.cls,k,s.source,"published project reference build",20,known_ids[base],"reference","holdout"))
        b.db.execute("INSERT INTO shelf SELECT ?,variant,source,permission FROM shelf WHERE identity=?",(k,base))
        if k=="EldritchKnight":
            b.db.execute("INSERT INTO feature_gate SELECT ?,level,resource_id,condition FROM feature_gate WHERE identity=?",(k,base))
            b.db.execute("INSERT INTO career_spell SELECT ?,variant,id,permission,unlock_level,condition FROM career_spell WHERE identity=?",(k,base))
        else:
            for g in range(1,21):
                fi,wa,ba=model.turret_levels(g)
                steps=[(q,l) for q,l in (("Fighter",fi),("Warlock",wa),("Bard",ba),(base,ba)) if l]
                for ch,l in steps:
                    for feat,cond in b.db.execute("SELECT resource_id,condition FROM feature_gate WHERE identity=? AND level=?",(ch,l)):
                        b.db.execute("INSERT OR IGNORE INTO feature_gate VALUES(?,?,?,?)",(k,g,feat,"class levels "+ch+" "+str(l)+("; "+cond if cond else "")))
            for n,(r,owners) in chosen.items():
                first=next((lv for lv in range(1,21) if model.knows("ValorTurret",lv,n) and max(model.slots("ValorTurret",lv),default=0)>=r["level"]),None)
                if first:b.db.execute("INSERT INTO career_spell VALUES(?,?,?,?,?,?)",(k,"same",b.lookup(n,"spell",r["source"]),"reference_build",first,""))
    b.db.executemany("INSERT INTO rank_exclusion VALUES(?,?)",[
        ("Fighter/Purple Dragon Knight (Banneret)/SCAG","superseded by FRHoF Banneret"),
        ("Wizard/Bladesinging/TCE","superseded by FRHoF Bladesinger")])
