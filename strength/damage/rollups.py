"""Small public tier views; source-level unrounded measurements remain authoritative."""
from contextlib import closing
import os
import json
from pathlib import Path
import sqlite3
from .store import connection,digest,file_sha,packed
from .tiers import tier_summary

def make(root,edition,*,include_named,basis=None):
    from .seal import scope_cells
    root=Path(root);classes=root/"damage-class-tiers.sqlite3"
    file=root/"damage-tiers.sqlite3" if include_named else classes;temp=root/(file.name+".building-"+str(os.getpid()))
    previous=root/"damage-class-ready.json";saved=json.loads(previous.read_bytes()).get("tier_views",{}) if previous.is_file() else {}
    reuse=bool(basis and saved.get("source_basis")==basis and classes.is_file() and saved.get("sha256")==file_sha(classes))
    if reuse and not include_named:return saved
    slots=set()
    with closing(connection(root/"damage.sqlite3")) as parent:
        expected,_=scope_cells(root,parent)
        for _,identity,shelf,level,lane,cls,mode in expected.values():
            slots.add((identity,shelf,"default",1+(level>=5)+(level>=11)+(level>=17),False))
    class_slots=len(slots)
    if include_named:
        from .named_cards import PERSONAL_ARCHIVE
        with closing(connection(root/PERSONAL_ARCHIVE)) as cards:
            for who,var,lv in cards.execute("SELECT id,variant,level FROM build"):
                slots.add((who,"manuscript",var,1+(lv>=5)+(lv>=11)+(lv>=17),True))
    with closing(sqlite3.connect(temp.resolve().as_uri(),uri=True)) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS tier(identity TEXT,shelf TEXT,variant TEXT,tier INTEGER,lane TEXT,named INTEGER,
          first_level INTEGER,last_level INTEGER,n REAL,own REAL,central REAL,self REAL,deployment REAL,scarce REAL,rich REAL,
          grade TEXT,ordinary_grade TEXT,conditional_ex INTEGER,stage_ex INTEGER,raw_screen REAL,numeric_proof TEXT,details BLOB,
          PRIMARY KEY(identity,shelf,variant,tier,lane)) WITHOUT ROWID""")
        # Only the unpublished temporary view can be truncated on retry.
        db.execute("DELETE FROM tier");total=0
        if reuse and include_named:
            db.execute("ATTACH DATABASE ? AS verified_classes",(classes.resolve().as_uri()+"?mode=ro",))
            db.execute("INSERT INTO tier SELECT * FROM verified_classes.tier WHERE named=0");db.commit()
            db.execute("DETACH DATABASE verified_classes");total=db.execute("SELECT count(*) FROM tier").fetchone()[0]
            if total!=6*class_slots:raise ValueError(("published class tier view is incomplete",total,class_slots))
        for who,shelf,var,tier,named in sorted(slots):
            if reuse and include_named and not named:continue
            data=tier_summary(root,who,tier,shelf=shelf,variant=var,edition=edition)
            for lane,measured in data["lanes"].items():
                levels=measured["levels"];screen=measured.get("raw_screen") or {};peak=screen.get("max") or {}
                terms=[(r["level"],r["proof"]) for r in levels]
                proof=digest((who,shelf,var,tier,lane,edition,terms))
                detail={k:measured[k] for k in ("conditional_ex","stage_ex","new_witness_required","named_counterexamples","named_witness_status")}
                detail.update(source_levels=terms,raw_screen=screen,sampling_uncertainty=measured.get("sampling_uncertainty"),policy_edition=edition)
                db.execute("INSERT OR REPLACE INTO tier VALUES("+",".join("?" for _ in range(22))+")",
                   (who,shelf,var,tier,lane,int(named),levels[0]["level"],levels[-1]["level"],
                    *(measured[k] for k in ("n","own","central","actor","deployed","scarce","rich")),
                    measured["grade"],measured["ordinary_grade"],len(measured["conditional_ex"]),len(measured["stage_ex"]),
                    peak.get("raw_group_hp_pct"),proof,packed(detail)))
                total+=1
            if total%60==0:db.commit()
        db.commit()
        if db.execute("PRAGMA quick_check").fetchone()[0]!="ok":raise ValueError("tier view integrity")
        if db.execute("SELECT count(*) FROM tier").fetchone()[0]!=total:raise ValueError("incomplete tier view")
    os.replace(temp,file)
    return {"file":file.name,"rows":total,"printed_tier_cases":len(slots),"includes_independent_manuscripts":include_named,
            "source_basis":basis,"sha256":file_sha(file)}
