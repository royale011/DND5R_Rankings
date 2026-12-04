"""Cumulative signed physical work, using unique qualified identity/shelf/level/lane keys."""
from __future__ import annotations
from collections import Counter,defaultdict
from contextlib import closing
from datetime import datetime,timezone
import json
import os
from pathlib import Path
from math import fsum
import sqlite3
import time
from .store import connection,digest
from .assignment import policy

def timed(out,host,who,shelf,lv,lanes,seconds,cpu,stats,error="",*,fixed_keys=()):
    p=Path(out)/"damage-work"/"costs.sqlite3";p.parent.mkdir(exist_ok=True,parents=True)
    db=sqlite3.connect(p,timeout=60)
    try:
        db.execute("""CREATE TABLE IF NOT EXISTS cost(id INTEGER PRIMARY KEY,at REAL NOT NULL,host TEXT NOT NULL,pid INTEGER NOT NULL,
               identity TEXT NOT NULL,shelf TEXT NOT NULL,level INTEGER NOT NULL,lanes INTEGER NOT NULL,seconds REAL NOT NULL,
               cpu_seconds REAL NOT NULL,stats TEXT NOT NULL,error TEXT NOT NULL)""")
        with db:
            receipt=db.execute("INSERT INTO cost(at,host,pid,identity,shelf,level,lanes,seconds,cpu_seconds,stats,error) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                              (time.time(),host,os.getpid(),who,shelf,lv,len(lanes),seconds,cpu,json.dumps(stats,separators=(",",":")),error)).lastrowid
            if fixed_keys:
                db.execute("""CREATE TABLE IF NOT EXISTS interval_fixed(cost INTEGER,lane TEXT,profile TEXT,measurement TEXT,
                        PRIMARY KEY(cost,lane,profile,measurement)) WITHOUT ROWID""")
                db.executemany("INSERT OR IGNORE INTO interval_fixed VALUES(?,?,?,?)",((receipt,*q) for q in fixed_keys))
    finally:db.close()

def source_summary(out):
    from strength.scope import public_keys
    folder=Path(out);ver=policy()["edition"];now=time.time()
    allowed=public_keys(folder)|{"EldritchKnight","ValorTurret"}
    with closing(connection(folder/"damage.sqlite3")) as db:
        rows=list(db.execute("""SELECT c.id,c.level,c.lane,i.identity,i.shelf,i.base,i.method,
                    v.proof AS done FROM cell c JOIN identity i ON i.id=c.who
                    LEFT JOIN current_cell v ON c.id=v.cell AND v.edition=?""",(ver,)))
        totals=Counter();signed=Counter();by=defaultdict(lambda:Counter());members=set();finished=set()
        for r in rows:
            who=r["identity"]
            group=("paid_control" if who.endswith(" [已付款本职]") else "build_control" if who in ("EldritchKnight","ValorTurret") else r["method"])
            if who not in allowed and group!="paid_control":continue
            totals[group]+=1;members.add(r["id"]);flag=r["done"] is not None;typ=f'{r["base"]}/L{r["level"]}'
            by[typ]["expected"]+=1
            if flag:
                signed[group]+=1;finished.add(r["id"]);by[typ]["signed"]+=1
        cutoff=datetime.fromtimestamp(now-3600,timezone.utc).isoformat(timespec="seconds")
        recent={r[0] for r in db.execute("""SELECT DISTINCT c.id FROM task t JOIN cell c ON c.who=t.who AND c.level=t.level AND c.lane=t.lane
            WHERE t.edition=? AND t.status='done' AND t.updated_at>=?""",(ver,cutoff))}&finished
        known=db.execute("SELECT COUNT(*) FROM current_fixed WHERE edition=?",(ver,)).fetchone()[0]
        received=db.execute("SELECT COUNT(*),coalesce(sum(cells),0) FROM imported_pc_receipt").fetchone() if db.execute("SELECT 1 FROM sqlite_master WHERE name='imported_pc_receipt'").fetchone() else (0,0)
    dispatch=[]
    for f in (folder/"damage-work"/("queue-"+ver[:18])).glob("dispatch-*.json"):
        try:q=json.loads(f.read_text("utf8"))
        except (ValueError,FileNotFoundError):continue
        active=q.get("active",[]);dispatch.append({"pid":int(f.stem.split("-")[-1]),"scope":q.get("scope"),"active":active,
                 "remaining_groups":q.get("remaining"),"failed_groups":len(q.get("failed",[])),"heartbeat":q.get("time"),
                 "process_exists":Path("/proc/"+f.stem.split("-")[-1]).is_dir() if os.name=="posix" else None})
    return {"time":datetime.now(timezone.utc).isoformat(timespec="seconds"),"edition":ver,"qualified":dict(totals),"complete":dict(signed),
            "qualified_cells":sum(totals.values()),"completed_cells":len(finished),"remaining_cells":len(members-finished),
            "completed_last_hour":len(recent),"checkpointed_fixed":known,
            "signed_by_class_level":dict(by),"imported_pc_packets":received[0],"pc_packet_cells_before_deduplication":received[1],
            "dispatchers":dispatch}

def local_summary(root):
    root=Path(root);ver=policy()["edition"];result={}
    for folder in sorted(root.iterdir()):
        p=folder/"damage.sqlite3";status=folder/"dispatch.json"
        if not p.is_file() or not status.is_file():continue
        s=json.loads(status.read_text("utf8"));db=connection(p)
        try:
            n=db.execute("SELECT COUNT(*) FROM current_cell WHERE edition=?",(ver,)).fetchone()[0]
            fixed=db.execute("SELECT COUNT(*) FROM current_fixed WHERE edition=?",(ver,)).fetchone()[0]
            cutoff=datetime.fromtimestamp(time.time()-3600,timezone.utc).isoformat(timespec="seconds")
            recent=db.execute("SELECT COUNT(*) FROM task WHERE edition=? AND status='done' AND updated_at>=?",(ver,cutoff)).fetchone()[0]
        finally:db.close()
        result[folder.name]={"cells":n,"fixed":fixed,"last_hour":recent,"current":[s.get("identity"),s.get("shelf"),s.get("level")],
             "failed_groups":len(s.get("failed",[])),"pid":s.get("pid"),"cpu_mask":s.get("physical_mask"),"heartbeat":s.get("time")}
    return {"time":datetime.now(timezone.utc).isoformat(timespec="seconds"),"edition":ver,"slots":result}

def main():
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument("folder",type=Path);parser.add_argument("--pc",action="store_true")
    parser.add_argument("--output",type=Path);a=parser.parse_args()
    value=local_summary(a.folder) if a.pc else source_summary(a.folder)
    if a.output:
        a.output.parent.mkdir(parents=True,exist_ok=True);temp=a.output.with_suffix(".part");temp.write_text(json.dumps(value,ensure_ascii=False,indent=2),"utf8");os.replace(temp,a.output)
    public={k:v for k,v in value.items() if k not in ("signed_by_class_level","dispatchers")}
    print(json.dumps(public,ensure_ascii=False))
if __name__=="__main__":main()
