"""Verify that every signed result has its actual choices, prerequisites and traceable alternatives."""
from collections import Counter,defaultdict
from contextlib import closing
import json
import os
from pathlib import Path
from .graph import catalog_files
from .store import connection,digest,unpack

def audit(root,db,edition,expected,*,queue_missing=False):
    root=Path(root);existing=set();acquired=set();inherited=set()
    for f in catalog_files((root,)):
        with closing(connection(f)) as source:
            existing.update(tuple(r) for r in source.execute("SELECT menu,measurement_key FROM evaluation"))
            acquired.update(r[0] for r in source.execute("SELECT key FROM menu"))
    for f in root.glob("damage-recipes-*.sqlite3"):
        with closing(connection(f)) as source:
            inherited.update(tuple(r) for r in source.execute("SELECT identity,shelf,level,profile,lane,raw_key FROM use_site"))
    wanted=set(expected);missing=Counter();by=defaultdict(set);examples=[];accepted=Counter();native_missing=[];methods=Counter()
    cursor=db.execute("""SELECT c.id,i.identity,i.shelf,i.base,i.method,f.level,f.profile,f.lane,f.provenance,f.measurement FROM current_fixed f
       JOIN identity i ON i.id=f.who JOIN cell c ON c.who=f.who AND c.level=f.level AND c.lane=f.lane WHERE f.edition=?""",(edition,))
    for row in cursor:
        if row["id"] not in wanted:continue
        proof=unpack(row["provenance"])
        name,shelf,lv,profile,lane=row["identity"],row["shelf"],row["level"],row["profile"],row["lane"]
        if raw:=proof.get("raw_key"):
            if (name,shelf,lv,profile,lane,raw) in inherited:
                accepted["inherited_complete_recipe"]+=1;continue
            defect="missing signed predecessor source menu"
            by[row["base"]].add(lv)
        elif (proof["menu"],proof["result"]) in existing:
            accepted["materialized_action_menu"]+=1;continue
        else:
            if row["base"]=="Warlord" and proof["menu"] in acquired:
                value=unpack(db.execute("SELECT body FROM current_value WHERE measurement=?",(row["measurement"],)).fetchone()[0])
                equipment=value.get("bannerOpportunity",{})
                if equipment.get("prior")==proof["menu"] and digest((proof["menu"],value))==proof["result"] and all((q["menu"],q["physical"]) in existing for q in equipment["equipment"]):
                    accepted["joint_held_banner_equipment"]+=1;continue
            defect="missing current action menu or fixed measurement"
            native_missing.append({'identity':name,'shelf':shelf,'level':lv,'lane':lane,'profile':profile,
                                   'measurement':row['measurement'],'menu':proof['menu'],'result':proof['result'],'source':proof.get('source'),'class':row['base']})
        missing[defect]+=1
        methods[(defect,row['method'])]+=1
        if len(examples)<14:examples.append((name,shelf,lv,lane,profile,defect))
    if queue_missing:
        from .handoff import atomic
        atomic(root/'damage-work/missing-current-action-graphs.json',json.dumps(native_missing,ensure_ascii=False,indent=2).encode())
        parent=root/"damage-work/priority"
        for cls,levels in by.items():
            for lv in sorted(levels):
                # A future pass after a PC handoff can add new distinct use sites
                # for the same class/level; the missing-count stamp distinguishes it.
                stamp=digest((cls,lv,len(inherited),sum(missing.values())))[:12]
                q=parent/"pending"/f"zzz-recipes-{cls.replace(' ','_')}-{lv}-{stamp}.json"
                if any((parent/s/q.name).exists() for s in ("pending","claimed","complete","failed")):continue
                t=q.with_suffix(".new");t.write_text(json.dumps({"operation":"source-recipes","class":cls,"levels":[lv]}),"utf8");os.replace(t,q)
    return {"complete":not missing,"action_menus":len(acquired),"resolved":dict(accepted),"missing":dict(missing),"examples":examples,
            "missing_by_method":[[defect,method,n] for (defect,method),n in sorted(methods.items())],
            "missing_current_examples":native_missing[:20],"missing_predecessor_levels":{c:sorted(v) for c,v in by.items()}}
