"""Join an independently regenerated sparse edition to the existing scoring and DPR readers."""
from contextlib import closing
from pathlib import Path
import json
import os

from .store import connection,create,digest,unpack
from .rebuild import impact,verify


def install_overlay(parent,measurements,destination,edition,change,*,shared=None):
    """Preserve the parent's integer addresses. Never copy or alter its physical shards."""
    from .replay import result_tables,aggregate
    from .variant import initialize
    from .source_revision import certify,needed
    from .store import set_meta
    parent=Path(parent).resolve();src=Path(measurements).resolve();out=Path(destination).resolve()
    if len({parent,src,out})!=3:raise ValueError("parent, sealed measurements, and overlay must be separate")
    reached=impact(parent,Path(shared or parent),change)
    from .rebuild import roster
    allowed={(who,s) for who,s,*_ in roster(Path(shared or parent))}
    required=[]
    for t in reached["rows"]:
        if (t["identity"],t["shelf"]) not in allowed:continue
        r={**t,"edition":edition,"method":"recomputed-source-inputs","profile":"*","affects_personal":True}
        r["key"]=digest((edition,r["identity"],r["shelf"],r["level"],r["lane"]));required.append(r)
    expected=[(t["identity"],t["shelf"],t["level"],t["lane"]) for t in required]
    checked=verify(src,edition,expected)
    if not checked["complete"]:raise ValueError(("complete the declared affected keys before linking",checked["missing"][:12]))
    initialize(parent,out,required,edition,change,impact=required,all_impact=True)
    fixed=0
    with closing(create(out)) as db,closing(connection(src/"damage.sqlite3")) as orig:
        result_tables(db)
        try:reference=os.path.relpath(src,out)
        except ValueError:reference=str(src)
        set_meta(db,"rebuild_action_source",reference)
        for t in required:
            who,s,lv,l=t["identity"],t["shelf"],t["level"],t["lane"]
            source_person=orig.execute("SELECT id FROM identity WHERE identity=? AND shelf=?",(who,s)).fetchone()[0]
            person=db.execute("SELECT id FROM identity WHERE identity=? AND shelf=?",(who,s)).fetchone()[0]
            cell=db.execute("SELECT id FROM cell WHERE who=? AND level=? AND lane=?",(person,lv,l)).fetchone()[0]
            source_proof=orig.execute("""SELECT q.proof FROM current_cell q JOIN cell c ON c.id=q.cell
                              WHERE c.who=? AND c.level=? AND c.lane=? AND q.edition=?""",(source_person,lv,l,edition)).fetchone()[0]
            for row in orig.execute("""SELECT f.*,v.body,v.sha256 FROM current_fixed f JOIN current_value v ON v.measurement=f.measurement
                                    WHERE who=? AND level=? AND lane=? AND edition=?""",(source_person,lv,l,edition)):
                old=db.execute("SELECT sha256 FROM current_value WHERE measurement=?",(row["measurement"],)).fetchone()
                if old and old[0]!=row["sha256"]:raise ValueError("different old/new immutable physical result")
                db.execute("INSERT OR IGNORE INTO current_value VALUES(?,?,?)",(row["measurement"],row["body"],row["sha256"]))
                old=db.execute("SELECT measurement,receipt,weight FROM current_fixed WHERE edition=? AND who=? AND level=? AND lane=? AND profile=?",
                        (edition,person,lv,l,row["profile"])).fetchone()
                if old and tuple(old)!=(row["measurement"],row["receipt"],row["weight"]):raise ValueError("a signed fixed entry cannot be overwritten")
                db.execute("INSERT OR IGNORE INTO current_fixed VALUES(?,?,?,?,?,?,?,?,?)",
                           (edition,person,lv,l,row["profile"],row["weight"],row["measurement"],row["receipt"],row["provenance"]))
                fixed+=1
            proof=aggregate(db,edition,cell,person,lv,l)
            if proof!=source_proof:raise ValueError(("mapped numerical receipt differs",who,s,lv,l))
            certify(db,edition,cell,needed(who,lv),proof)
            db.execute("UPDATE task SET status='done',receipt=? WHERE id=?",(proof,t["key"]))
        db.commit()
    return {"edition":edition,"parent":str(parent),"overlay":str(out),"cells":len(required),"fixed":fixed,
            "numerical_receipts":checked["scope_values_sha256"],"retained_action_data":str(src)}
