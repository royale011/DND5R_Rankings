"""Merge independently replayed SCC panels and certified untouched physical seats."""
import argparse
from contextlib import closing
from collections import Counter
import gzip
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile

from .build import encode
from .core import FIXED,REF,PAID,packed,sha
from .scc_panels import read,path_for
from .store import FunctionStore
from strength.storage import write_json


def publish(root,source_dir,partial=False):
    root,source_dir=Path(root),Path(source_dir)
    counts=Counter();missing=[];variants=set()
    inputs=hashlib.sha256()
    for family,pattern in (("cards","L*/*.json.gz"),("scope","level-*.json.gz"),("levels","level-*.json.gz")):
        for p in sorted((source_dir/family).glob(pattern)):
            inputs.update(p.relative_to(source_dir).as_posix().encode());inputs.update(bytes.fromhex(sha(p)))
    fingerprint=inputs.hexdigest()
    complete=root/"function-counterfactual.json";file=root/"function-counterfactual.sqlite3"
    current=root/"function-current.sqlite3"
    overlay={"root_function_sha256":sha(current) if current.is_file() else None,"actors":[]}
    if current.is_file():
        with closing(sqlite3.connect(current.resolve().as_uri()+"?mode=ro",uri=True)) as active:
            overlay["actors"]=[r[0] for r in active.execute("SELECT DISTINCT who FROM accepted ORDER BY who")]
    if not partial and complete.is_file() and file.is_file():
        old=json.loads(complete.read_bytes())
        if old.get("complete") and old.get("measured_inputs_sha256")==fingerprint and old["sha256"]==sha(file):
            old.update(current_budget_overlay=overlay,joint_current_domains="These affected actors are evaluated jointly with the requested spell regime by FunctionStore. This archive independently preserves the original SCC-only intervention.")
            write_json(complete,old);return old
    with tempfile.NamedTemporaryFile(dir=root,delete=False) as fp:tmp=Path(fp.name)
    try:
        with FunctionStore(root) as store,closing(sqlite3.connect(tmp)) as db:
            db.executescript("""
                CREATE TABLE panel(study TEXT,cohort INTEGER,who TEXT,lv INTEGER,subject BLOB,ordinary BLOB,fixed BLOB,
                                   witness TEXT,PRIMARY KEY(study,cohort,who,lv)) WITHOUT ROWID;
                CREATE TABLE source(lv INTEGER PRIMARY KEY,sha256 TEXT,scope_sha256 TEXT,rows INTEGER);
            """)
            for lv in range(1,21):
                manifest=source_dir/"levels"/f"level-{lv}.json.gz"
                if not manifest.is_file():
                    missing.append(lv)
                    continue
                m=read(manifest);scope_file=source_dir/"scope"/f"level-{lv}.json.gz";sc=read(scope_file)
                if not m["complete"] or m["source"]!=sc["source"]:raise ValueError(("unconfirmed receipt source",lv))
                variants.add(m["source"])
                if len(variants)>1:raise ValueError("incompatible SCC evaluator generations")
                eligible={(c,k):n for c,k,n in sc["actual_prepared_or_permitted_book"]}
                def arm(co,key,r):
                    if not eligible.get((co,key),0):return None
                    path=path_for(source_dir,co,key,lv)
                    if not path.is_file():raise ValueError(("eligible side has no actual joint confirmation",lv,co,key))
                    q=read(path)
                    if q["source"]!=m["source"] or not q["complete"] or q["joint_sha256"]!=hashlib.sha256(packed(q["arms"]).encode()).hexdigest():
                        raise ValueError(("corrupt SCC proof",lv,co,key))
                    # A different already-confirmed preferred action on the former
                    # card cannot be discarded by an equivalent perturbation.
                    before,after=q["arms"]["on"][r],q["arms"]["off"][r]
                    return before,after,q["joint_sha256"]
                for co,key in eligible:
                    if co==0 and key!=REF and key!=FIXED and not store.names[key]["official"]:continue
                    if co==3 and key not in (REF,"Bard","Gunslinger/Spellslinger/ValdaGunslinger [关联出版物·仅换燃烧之手]"):continue
                    if co==1 and key==FIXED:continue
                    if key not in (REF,FIXED) and not store.names[key]["public"] and not key.endswith(PAID) and not key.startswith("base:@shelf/"):continue
                    _,_,c=store._data(co,key,lv,"standard",0)
                    if not c:continue
                    b=c["panel_ref"] or store._data(co,REF,lv,"standard",0)[2]["panel"]
                    h=c["panel_bard"] or store._data(co,"Bard",lv,"standard",0)[2]["panel"]
                    act=arm(co,key,0)
                    ordinary=None
                    rear_key=FIXED if co==0 and (co,FIXED) in eligible else "Bard"
                    # The simultaneous arms for one subject contain the exact fixed
                    # panel variant, even when another Bard career differs.
                    if act:
                        ordinary=arm(co,key,1);fixed=arm(co,key,2)
                    else:
                        if eligible.get((co,REF),0):ordinary=arm(co,REF,1)
                        fixed=arm(co,rear_key,2)
                    proof=[];matrices=[]
                    for baseline,trial in ((c["panel"],act),(b,ordinary),(h,fixed)):
                        if not trial:
                            matrices.append(baseline);proof.append("actual source absent");counts["no eligible action"]+=1;continue
                        before,after,cert=trial;mat=[]
                        for j,vals in enumerate(baseline):
                            row=[]
                            for i,x in enumerate(vals):
                                if abs(before[j][i]-after[j][i])<1e-12:row.append(x)
                                elif abs(before[j][i]-x)<=2e-8:row.append(after[j][i])
                                else:raise ValueError(("interacting nonidentical measured baseline needs replay",lv,co,key,j,i,before[j][i],x))
                            mat.append(row)
                        matrices.append(mat);proof.append(cert);counts["joint roles"]+=1
                    db.execute("INSERT INTO panel VALUES (?,?,?,?,?,?,?,?)",("scc-off",co,key,lv,*(encode(v) for v in matrices),packed(proof)))
                    counts["rows"]+=1
                db.execute("INSERT INTO source VALUES (?,?,?,?)",(lv,sha(manifest),sha(scope_file),len(eligible)));db.commit()
        if missing and not partial:raise ValueError(("SCC levels still in flight",missing))
        dest=root/("function-counterfactual-partial.sqlite3" if missing else "function-counterfactual.sqlite3")
        os.replace(tmp,dest)
        write_json(root/("function-counterfactual-partial.json" if missing else "function-counterfactual.json"),
                   {"missing":missing,"complete":not missing,"counts":dict(counts),"physical_source":list(variants),
                    "measured_inputs_sha256":fingerprint,"database":dest.name,"sha256":sha(dest),
                    "current_budget_overlay":overlay,"joint_current_domains":"These affected actors are evaluated jointly with the requested spell regime by FunctionStore. This archive independently preserves the original SCC-only intervention."})
    finally:tmp.unlink(missing_ok=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("stage",type=Path);p.add_argument("inputs",type=Path);p.add_argument("--partial",action="store_true")
    a=p.parse_args();publish(a.stage,a.inputs,a.partial)
