"""Small private-to-the-scenario ledger over an immutable, read-only parent damage edition."""
from __future__ import annotations
import json
from contextlib import closing
from pathlib import Path
from .store import connection,create,digest,get_meta,identity_id,set_meta
from .query import NeedsReplay
from .reference import physical_edition


def source_of(directory):
    directory=Path(directory).resolve()
    dbfile=directory/"damage.sqlite3"
    if not dbfile.is_file():return directory
    with closing(connection(dbfile)) as db:
        root=get_meta(db,"variant_parent")
    return Path(root) if root else directory

def parent_signature(root):
    f=Path(root)/"damage-manifest.json"
    if not f.is_file():f=Path(root)/"damage-class-ready.json"
    if not f.is_file():return None
    data=json.loads(f.read_text("utf8"))
    return [data.get("edition"),data.get("ordered_unrounded_sha256")] if data.get("complete") else None

def same_parent(parent,delta):
    source=Path(parent.execute("PRAGMA database_list").fetchone()[2]).resolve().parent
    named=get_meta(delta,"variant_parent")
    if named and Path(named).resolve()==source:return True
    proof=get_meta(delta,"variant_parent_signature")
    return bool(proof and proof==parent_signature(source))


def impact_registered(base_dir,variant_dir,edition):
    root=Path(variant_dir)/"damage.sqlite3"
    if not root.is_file():return False
    with closing(connection(root)) as db:
        if get_meta(db,"variant_edition")!=edition or get_meta(db,"variant_parent")!=str(Path(base_dir).resolve()):return False
        return get_meta(db,"complete_impact_edition")==edition

def initialize(base_dir,variant_dir,tasks,edition,change,*,impact=None,all_impact=False):
    base=Path(base_dir).resolve();out=Path(variant_dir).resolve()
    if out==base or ((out/"damage.sqlite3").exists() and (base/"damage.sqlite3").exists()
                     and (out/"damage.sqlite3").samefile(base/"damage.sqlite3")):
        raise ValueError("a counterfactual needs a separate writable database")
    existing=(out/"damage.sqlite3").exists()
    with closing(create(out)) as db,closing(connection(base/"damage.sqlite3")) as parent:
        prior=get_meta(db,"variant_parent")
        if existing and not prior:raise ValueError(("destination is already an independent numeric collection",out))
        if prior and (not same_parent(parent,db) or get_meta(db,"variant_edition")!=edition):raise ValueError("different parent or joint intervention")
        set_meta(db,"variant_parent",str(base));set_meta(db,"variant_edition",edition);set_meta(db,"variant_change",change)
        sig=parent_signature(base)
        if sig:set_meta(db,"variant_parent_signature",sig)
        db.execute("""CREATE TABLE IF NOT EXISTS required_cell(cell INTEGER PRIMARY KEY REFERENCES cell,method TEXT NOT NULL,
            changes TEXT NOT NULL,affects_personal INTEGER NOT NULL DEFAULT 1)""")
        if "affects_personal" not in {r[1] for r in db.execute("PRAGMA table_info(required_cell)")}:
            db.execute("ALTER TABLE required_cell ADD COLUMN affects_personal INTEGER NOT NULL DEFAULT 1")
        db.execute("""CREATE TABLE IF NOT EXISTS provenance_parent(key TEXT PRIMARY KEY,signature TEXT NOT NULL) WITHOUT ROWID""")
        execute_keys={t["key"] for t in tasks}
        for t in impact if impact is not None else tasks:
            who=identity_id(parent,t["identity"],t["shelf"])
            person=parent.execute("SELECT * FROM identity WHERE id=?",(who,)).fetchone()
            row=parent.execute("SELECT * FROM cell WHERE who=? AND level=? AND lane=?",(who,t["level"],t["lane"])).fetchone()
            if row is None:raise KeyError(t["key"])
            db.execute("INSERT OR IGNORE INTO identity VALUES(?,?,?,?,?,?)",tuple(person))
            db.execute("INSERT OR IGNORE INTO cell VALUES(?,?,?,?)",tuple(row))
            db.execute("INSERT OR REPLACE INTO required_cell VALUES(?,?,?,?)",(row["id"],t["method"],json.dumps(t["reasons"],ensure_ascii=False),int(t.get("affects_personal",True))))
            if t["key"] not in execute_keys:continue
            db.execute("""INSERT OR IGNORE INTO task(id,who,level,lane,profile,reason,edition,status)
                VALUES(?,?,?,?,?,?,?,'queued')""",(t["key"],who,t["level"],t["lane"],t["profile"],t["method"],edition))
            sig=parent.execute("SELECT proof FROM personal WHERE cell=?",(row["id"],)).fetchone()
            if sig:db.execute("INSERT OR IGNORE INTO provenance_parent VALUES(?,?)",(str(row["id"]),sig[0]))
        if all_impact:set_meta(db,"complete_impact_edition",edition)
        db.commit()
    return out


class Overlay:
    def __init__(self,parent,edition,directory=None):
        self.parent=parent;self.edition=edition
        self.delta=connection(Path(directory)/"damage.sqlite3") if directory else None
        if self.delta:
            marker=get_meta(self.delta,"variant_edition")
            if marker!=edition or not same_parent(parent,self.delta):raise ValueError(("wrong scenario or parent database",marker,edition))
        self.source_edition=physical_edition(parent)
        self.cache={}

    def close(self):
        if self.delta:self.delta.close()

    def person(self,who,lv):
        k=(who,lv)
        if k in self.cache:return self.cache[k]
        items={r["lane"]:dict(r) for r in self.parent.execute("""SELECT c.lane,p.* FROM cell c
             JOIN personal p ON c.id=p.cell WHERE c.who=? AND c.level=?""",(who,lv))}
        if not self.edition:
            self.cache[k]=items;return items
        def apply(db,edition):
            if not edition:return set()
            exists=db.execute("SELECT 1 FROM sqlite_master WHERE name='current_cell'").fetchone()
            if not exists:return set()
            applied=set()
            for r in db.execute("""SELECT c.lane,v.* FROM cell c JOIN current_cell v ON v.cell=c.id
                        WHERE v.edition=? AND c.who=? AND c.level=?""",(edition,who,lv)):
                slot=items.get(r["lane"])
                if slot is None:continue
                slot.update(n=r["n"],own=r["own"],n_raw=r["n_raw"],own_raw=r["own_raw"],proof=r["proof"],
                            method="signed-vector:"+edition[:16]);applied.add(r["lane"])
            return applied
        if self.delta:
            apply(self.parent,self.source_edition)
            observed=apply(self.delta,self.edition)
            required={r[0] for r in self.delta.execute("""SELECT c.lane FROM required_cell x JOIN cell c ON c.id=x.cell
                WHERE c.who=? AND c.level=? AND x.affects_personal=1 AND x.method<>'reweight-saved-windows'""",(who,lv))}
            if required-observed:raise NeedsReplay(("not yet measured in this joint scenario",who,lv,sorted(required-observed)))
        else:
            observed=apply(self.parent,self.edition)
            if set(items)-observed:raise NeedsReplay(("requested edition has unmeasured eligible lanes",self.edition,who,lv,sorted(set(items)-observed)))
        self.cache[k]=items
        return items
