"""Reprice only a printed feature whose actual level and source were revised."""
from functools import cache
from pathlib import Path
import json
from .store import digest

@cache
def rules():
    p=Path(__file__).parent
    registered=json.loads((p/"printed-revisions.json").read_text("utf8"))
    # Freeze the accepted first semantic revision. Additional printed features
    # have narrower stamps, so editing one spell cannot invalidate an unrelated
    # martial subclass or its older levels.
    code="2d09baf3febd8a259b9fd82fc670f628fb7a465f5c172d1e1fb2c72e35f7fb8a"
    return registered,code

def needed(identity,level):
    registered,code=rules()
    active=sorted(k for k,v in registered.get(identity,{}).items() if level>=v)
    if not active:return None
    second={"Infusion of Eloquence","Focused Expression","Empowered Psionics","Abyssal Explosion","Technovirus"}
    bonus={"Light 'Em Up","Shifting the Odds","Brilliant Rage","Kinetic Artistry","Abyssal Rupture","Create Void"}
    if "Magic Missile Savant" in active:return digest((code,identity,active,"additional darts, free pool, true upcast rank and one Giga charge/1"))
    if identity=="Wizard/School of Biomancy/HelianasGuidetoMonsterHunting" and "printed Attack action and fixed school choice" in active:
        return digest((code,identity,active,"one hour capsule, locked exclusive mode and Swift single/area action slots/2"))
    if "printed Attack action and fixed school choice" in active:
        return digest((code,identity,active,"paid actual attack, cantrip replacement, chosen school or capsule/1"))
    if "Strixhaven class feature slot" in active:
        return digest((code,identity,active,"UA class slot 3,6,10/14/18; actual assigned feature","paid source selection/2"))
    if bonus.intersection(active):return digest((code,identity,active,"actual same-target bonus opportunity/1",bool(second.intersection(active))))
    if second.intersection(active):return digest((code,identity,active,"paid-source-spell/2"))
    return digest((code,identity,active))

def tables(db):
    db.executescript("""CREATE TABLE IF NOT EXISTS active_source_lane(
      edition TEXT NOT NULL,cell INTEGER NOT NULL,rule TEXT NOT NULL,proof TEXT NOT NULL,PRIMARY KEY(edition,cell)) WITHOUT ROWID;
      CREATE TABLE IF NOT EXISTS archived_source_cell AS SELECT *,'' AS reason FROM current_cell WHERE 0;
      CREATE TABLE IF NOT EXISTS archived_source_fixed AS SELECT *,'' AS reason FROM current_fixed WHERE 0;
      CREATE INDEX IF NOT EXISTS historical_printed_source ON archived_source_cell(edition,cell,proof);
      """)

def proven(db,edition,cell,rule):
    row=db.execute("""SELECT 1 FROM active_source_lane a JOIN current_cell c ON a.cell=c.cell AND a.edition=c.edition AND a.proof=c.proof
                        WHERE a.edition=? AND a.cell=? AND a.rule=?""",(edition,cell,rule)).fetchone()
    return bool(row)

def archive(db,edition,cell,rule):
    # Keep every discarded numerical receipt and its fixed parents as a signed
    # historical projection. Immutable physical outcomes continue to be deduplicated.
    if proven(db,edition,cell,rule):return
    case=db.execute("SELECT who,level,lane FROM cell WHERE id=?",(cell,)).fetchone()
    db.execute("INSERT INTO archived_source_cell SELECT *,? FROM current_cell WHERE edition=? AND cell=?",(rule,edition,cell))
    db.execute("INSERT INTO archived_source_fixed SELECT *,? FROM current_fixed WHERE edition=? AND who=? AND level=? AND lane=?",(rule,edition,*case))
    db.execute("DELETE FROM current_cell WHERE edition=? AND cell=?",(edition,cell))
    db.execute("DELETE FROM current_fixed WHERE edition=? AND who=? AND level=? AND lane=?",(edition,*case))
    db.execute("UPDATE task SET status='queued',receipt=NULL,lease=NULL WHERE edition=? AND who=? AND level=? AND lane=?",(edition,*case))

def prepare(db,edition,cell,rule,*,commit=True):
    if not rule:return
    if proven(db,edition,cell,rule):return
    pending=db.execute("SELECT 1 FROM active_source_lane WHERE edition=? AND cell=? AND rule=? AND proof='running'",(edition,cell,rule)).fetchone()
    unsigned=db.execute("SELECT 1 FROM current_cell WHERE edition=? AND cell=?",(edition,cell)).fetchone()
    if not pending or unsigned:
        from contextlib import nullcontext
        with (db if commit else nullcontext()):
            archive(db,edition,cell,rule)
            db.execute("INSERT OR REPLACE INTO active_source_lane VALUES(?,?,?,'running')",(edition,cell,rule))

def certify(db,edition,cell,rule,proof):
    if rule:db.execute("INSERT OR REPLACE INTO active_source_lane VALUES(?,?,?,?)",(edition,cell,rule,proof))

def stale(db,edition,root):
    from .scope import included
    reg,_=rules();result=[]
    marker=db.execute("SELECT 1 FROM sqlite_master WHERE name='active_source_lane'").fetchone()
    for who in reg:
        if not included(root,who):continue
        for r in db.execute("""SELECT i.base,i.shelf,c.level,c.lane,c.id,v.proof FROM identity i
          JOIN cell c ON i.id=c.who JOIN current_cell v ON c.id=v.cell
          WHERE i.identity=? AND v.edition=? ORDER BY c.level,c.lane""",(who,edition)):
            rule=needed(who,r["level"])
            if rule and (not marker or not proven(db,edition,r["id"],rule)):
                result.append((who,r["shelf"],r["level"],r["lane"],r["base"],r["proof"]))
    return result

def replay_stale(root,entries):
    from .replay import replay
    from .assignment import policy
    from .store import connection
    from contextlib import closing
    from collections import defaultdict
    group=defaultdict(list)
    for who,shelf,lv,lane in entries:group[who,shelf,lv].append(lane)
    signed={}
    for (who,shelf,lv),lanes in group.items():
        result=replay(root,identity=who,shelves=[shelf],levels=[lv],lanes=lanes)
        if result.get("held_by_other_current_worker"):
            from .cohort_lock import HeldByCurrentWorker
            raise HeldByCurrentWorker((who,shelf,lv))
        with closing(connection(Path(root)/"damage.sqlite3")) as db:
            for lane in lanes:
                c=db.execute("SELECT c.id FROM cell c JOIN identity i ON i.id=c.who WHERE i.identity=? AND i.shelf=? AND c.level=? AND c.lane=?",(who,shelf,lv,lane)).fetchone()
                if not c or not proven(db,policy()["edition"],c[0],needed(who,lv)):raise ValueError(("source-specific correction unfinished",who,shelf,lv,lane))
                signed[f"{who}/{shelf}/{lv}/{lane}"]=db.execute("SELECT proof FROM active_source_lane WHERE edition=? AND cell=?",(policy()["edition"],c[0])).fetchone()[0]
    return signed
