"""One fixed-character level between ordinary PC groups, under the same four-CPU lease."""
from __future__ import annotations
from contextlib import closing
from pathlib import Path
import json
import os
import sqlite3
import time
import traceback
from .store import connection,digest
from .named_engine import run_cases,RESULTS
from .named_cards import PERSONAL_ARCHIVE

def cards_in(path):
    if not path.is_file():
        return []
    with closing(connection(path)) as db:
        return [tuple(v) for v in db.execute("SELECT id,variant,level,proof FROM build ORDER BY level,id,variant")]

def registry(work,slot):
    from .pc_claims import process
    path=Path(work)/"named";path.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(path/"claims.sqlite3",timeout=60,isolation_level=None)
    db.executescript("""PRAGMA journal_mode=WAL;
       CREATE TABLE IF NOT EXISTS consumer(slot INTEGER PRIMARY KEY,pid INTEGER,birth INTEGER);
       CREATE TABLE IF NOT EXISTS paid(k TEXT PRIMARY KEY,pid INTEGER,birth INTEGER,state TEXT,choice TEXT,updated REAL) WITHOUT ROWID;""")
    pid=os.getpid();birth=process(pid)
    if birth is None:raise RuntimeError("unverified PC manuscript worker")
    db.execute("INSERT OR REPLACE INTO consumer VALUES(?,?,?)",(slot,pid,birth))
    return db

def register(work,slot):
    with closing(registry(work,slot)):pass

def one(source,work,*,only=None,slot=None):
    source=Path(source);dest=Path(work)/"named";dest.mkdir(exist_ok=True,parents=True)
    actual=source/PERSONAL_ARCHIVE;mine=dest/PERSONAL_ARCHIVE
    raw=cards_in(actual)
    if not raw:
        raise ValueError(("published manuscript cards missing",str(actual)))
    if not mine.is_file():
        q=mine.with_suffix("."+str(os.getpid())+".new")
        with closing(connection(actual)) as master,closing(sqlite3.connect(q)) as copy:
            master.backup(copy)
        if cards_in(q)!=raw:
            raise ValueError("source cards changed during snapshot")
        try:os.link(q,mine)
        except FileExistsError:pass
        finally:q.unlink(missing_ok=True)
    done=set()
    if (dest/RESULTS).exists():
        with closing(connection(dest/RESULTS)) as db:
            from .named_defender import valid_lanes,revision
            done={tuple(v) for v in db.execute("SELECT identity,variant,level,source_card FROM lane GROUP BY identity,variant,level,source_card HAVING COUNT(*)=6")}
            done={r for r in done if not revision(r[0],r[2],"ranged_burst") or len(valid_lanes(db,*r))==6}
    failures=dest/"failed";failures.mkdir(exist_ok=True)
    # A failed candidate must not prevent an unrelated published character from
    # finishing. Its source/replay ticket remains explicit until a repaired run.
    remain=[r for r in raw if r not in done and (not only or r[0]==only) and not (failures/(digest(r)+".json")).is_file()]
    if slot in (0,3):
        remain=[r for r in remain if int(digest((r[0],r[1]))[:8],16)%2==(slot==3)]
    if not remain:return False
    # Keep the core-class/subclass full queue primary; put representative cut points
    # early in the independent named-build ledger, which always retains all real levels.
    sequence=(1,20,3,11,5,17,2,6,4,8,7,9,10,12,13,14,15,16,18,19)
    if slot is None:
        who,var,lv,sig=min(remain,key=lambda r:(sequence.index(r[2]),r[0],r[1]));leased=None
    else:
        from .pc_claims import process
        leased=registry(work,slot)
        if slot not in (0,3) and leased.execute("SELECT count(*) FROM consumer WHERE slot IN (0,3)").fetchone()[0]!=2:
            leased.close();return False
        from collections import Counter
        stage=lambda l:1+(l>=5)+(l>=11)+(l>=17)
        pending=Counter((r[0],r[1],stage(r[2])) for r in remain)
        ordered=sorted(remain,key=lambda r:((pending[r[0],r[1],stage(r[2])] if slot not in (0,3) else 0),sequence.index(r[2]),r[0],r[1]))
        selected=None;leased.execute("BEGIN IMMEDIATE")
        for row in ordered:
            key=digest(row);prior=leased.execute("SELECT pid,birth,state FROM paid WHERE k=?",(key,)).fetchone()
            if prior and prior[2]=="running" and process(prior[0])==prior[1]:continue
            # Close the race between the source snapshot and the earlier check.
            if (dest/RESULTS).exists():
                from .named_defender import valid_lanes
                with closing(connection(dest/RESULTS)) as db:
                    if len(valid_lanes(db,*row))==6:continue
            selected=row;break
        if selected is None:
            leased.commit();leased.close();return False
        who,var,lv,sig=selected;pid=os.getpid()
        leased.execute("INSERT OR REPLACE INTO paid VALUES(?,?,?,?,?,?)",(digest(selected),pid,process(pid),"running",str(selected),time.time()));leased.commit()
    try:
        result=run_cases(dest,[(who,var)],[lv],source_dir=source)
    except Exception as exc:
        ticket={"identity":who,"variant":var,"level":lv,"source":sig,"error":repr(exc),"traceback":traceback.format_exc()}
        q=failures/(digest((who,var,lv,sig))+".new");q.write_text(json.dumps(ticket,ensure_ascii=False),"utf8")
        os.replace(q,q.with_suffix(".json"))
        if leased:
            leased.execute("UPDATE paid SET state='failed',updated=? WHERE k=?",(time.time(),digest((who,var,lv,sig))));leased.close()
        return True
    if leased:
        leased.execute("UPDATE paid SET state='signed',updated=? WHERE k=?",(time.time(),digest((who,var,lv,sig))));leased.close()
    receipt=dest/"progress.json"
    q=receipt.with_suffix("."+str(os.getpid())+".new");q.write_text(json.dumps({"identity":who,"variant":var,"level":lv,"source":sig,"result":result,
                                         "previous_complete_levels":len(done),"seconds":time.time()},ensure_ascii=False),"utf8");os.replace(q,receipt)
    return True
