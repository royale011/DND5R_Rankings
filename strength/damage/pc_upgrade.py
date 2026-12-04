"""Move an original PC producer to the sealed worker package before its next unpaid roll."""
from contextlib import closing
from pathlib import Path
import argparse
import json
import os
import sqlite3
import subprocess
import sys
import time
from .assignment import SLOTS,policy,slot_for
from .handoff import atomic
from .pc_claims import process
from .source_snapshot import ROOT
from .store import connection

def run(root,work,slot,pid):
    if os.name!="nt" or slot not in range(4):raise ValueError("only an explicit original Windows vector worker is eligible")
    if "mingw" in sys.executable.casefold():raise ValueError("use native MSVC Python for Windows process handles")
    birth=process(pid);ed=policy()["edition"]
    if birth is None:raise ValueError(("the requested producer no longer exists",pid))
    current=json.loads((work/SLOTS[slot][0]/"dispatch.json").read_bytes())
    if current["pid"]!=pid:raise ValueError(("wrong live dispatch record",slot,pid))
    with closing(sqlite3.connect(work/"pc-cohorts.sqlite3",timeout=90)) as leases,leases:
        row=leases.execute("SELECT pid,birth FROM consumer WHERE slot=?",(slot,)).fetchone()
        if row!=(pid,birth):raise ValueError(("live slot owner differs",row,slot,pid))
        leases.execute("CREATE TABLE IF NOT EXISTS rotate_source_worker(pid INTEGER PRIMARY KEY,birth INTEGER NOT NULL)")
        leases.execute("INSERT OR REPLACE INTO rotate_source_worker VALUES(?,?)",(pid,birth))
        leases.execute("""CREATE TRIGGER IF NOT EXISTS rotate_at_next_unclaimed_cohort BEFORE INSERT ON unit
          WHEN EXISTS(SELECT 1 FROM rotate_source_worker s WHERE s.pid=NEW.pid AND s.birth=NEW.birth)
          BEGIN SELECT RAISE(ABORT,'CERTIFIED_PC_SOURCE_ROTATION_BEFORE_NEW_COHORT'); END""")
        held=leases.execute("SELECT identity,shelf,level FROM unit WHERE pid=? AND birth=? AND state='running' AND edition=?",(pid,birth,ed)).fetchall()
    guard=None;stats={}
    try:
        if len(held)>1:raise ValueError(("multiple active source rows",pid,held))
        if held:
            who,s,lv=held[0]
            with closing(connection(root/"damage.sqlite3")) as d:
                cls=d.execute("SELECT base FROM identity WHERE identity=? AND shelf=?",(who,s)).fetchone()[0]
            loc=work/SLOTS[slot_for(who,cls,lv,s)][0];guard=loc/"damage-actions.sqlite3"
            def count_fixed():
                with closing(connection(loc/"damage.sqlite3")) as d:
                    return d.execute("""SELECT count(*) FROM current_fixed f JOIN identity i ON i.id=f.who WHERE f.edition=?
                              AND i.identity=? AND i.shelf=? AND f.level=?""",(ed,who,s,lv)).fetchone()[0]
            stats.update(identity=who,shelf=s,level=lv,fixed_before=count_fixed())
            if guard.is_file():
                with closing(connection(guard,write=True)) as d,d:
                    d.execute("CREATE TABLE IF NOT EXISTS source_worker_before_roll(pid INTEGER PRIMARY KEY,identity TEXT,shelf TEXT,level INTEGER)")
                    d.execute("INSERT OR REPLACE INTO source_worker_before_roll VALUES(?,?,?,?)",(pid,who,s,lv))
                    d.execute("""CREATE TRIGGER IF NOT EXISTS upgrade_only_before_a_new_paid_roll BEFORE INSERT ON actor_card
                      WHEN EXISTS(SELECT 1 FROM source_worker_before_roll x WHERE x.identity=NEW.identity AND x.shelf=NEW.shelf AND x.level=NEW.level)
                      BEGIN SELECT RAISE(ABORT,'CERTIFIED_PC_SOURCE_UPGRADE_AFTER_PRECEDING_FIXED_CHOICE'); END""")
        while process(pid)==birth:time.sleep(.5)
        if held:stats["fixed_after"]=count_fixed()
    finally:
        if guard is not None and guard.is_file():
            with closing(connection(guard,write=True)) as d,d:
                if d.execute("SELECT 1 FROM sqlite_master WHERE name='source_worker_before_roll'").fetchone():
                    d.execute("DELETE FROM source_worker_before_roll WHERE pid=?",(pid,))
                    if not d.execute("SELECT 1 FROM source_worker_before_roll").fetchone():
                        d.execute("DROP TRIGGER IF EXISTS upgrade_only_before_a_new_paid_roll");d.execute("DROP TABLE source_worker_before_roll")
        with closing(sqlite3.connect(work/"pc-cohorts.sqlite3",timeout=90)) as d,d:
            d.execute("DELETE FROM rotate_source_worker WHERE pid=? AND birth=?",(pid,birth))
            if not d.execute("SELECT 1 FROM rotate_source_worker").fetchone():
                d.execute("DROP TRIGGER IF EXISTS rotate_at_next_unclaimed_cohort");d.execute("DROP TABLE rotate_source_worker")
    signature=json.loads((ROOT/"tmp/strength-vectors/damage-code/active.json").read_bytes())["source_bundle"]
    atomic(work/f"native-reload-{slot}-{pid}.json",json.dumps({"old_pid":pid,"birth":birth,"new_generation":signature,
            "no_numeric_child_stopped":True,"at":time.time(),**stats},ensure_ascii=False).encode())
    return subprocess.run([sys.executable,"-Bu","-m","strength.windows_cpu","--tag","dpr","--slots","1","--wait","86400","--",
                  sys.executable,"-B","-X","utf8","-u","-m","strength.damage.pc_worker","--source",str(root),"--work",str(work),"--slot",str(slot)]).returncode

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--source",type=Path,required=True);p.add_argument("--work",type=Path,required=True)
    p.add_argument("--slot",type=int,required=True);p.add_argument("--pid",type=int,required=True);a=p.parse_args()
    raise SystemExit(run(a.source.resolve(),a.work.resolve(),a.slot,a.pid))
