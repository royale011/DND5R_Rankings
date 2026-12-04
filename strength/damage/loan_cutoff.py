"""Yield an already running old PC borrower before its next numerical roll, after its current fixed transaction."""
from contextlib import closing
from pathlib import Path
import argparse
import json
import os
import sqlite3
import time
from .pc_claims import process
from .store import connection
from .assignment import SLOTS,slot_for,policy
from .handoff import atomic

def cutoff(work,slot):
    if os.name!="nt" or slot not in (10,12,14):raise ValueError("only the three explicit Windows elastic loans are supported")
    work=Path(work);pause=work/f"assist{slot}.pause"
    if not pause.is_file():raise ValueError("the next physical loan must already be closed to new tickets")
    row=json.loads((work/f"assist{slot}.json").read_bytes())
    if row["state"]!="working":return {"previous_ticket_already_finished":True}
    who,shelf,lv,pid=row["identity"],row["shelf"],row["level"],row["pid"]
    with closing(connection(work/"pc-cohorts.sqlite3")) as claims:
        task=claims.execute("SELECT birth FROM unit WHERE edition=? AND identity=? AND shelf=? AND level=? AND pid=? AND slot=? AND state='running'",
                           (policy()["edition"],who,shelf,lv,pid,slot)).fetchone()
    if not task or process(pid)!=task[0]:return {"previous_ticket_already_finished":True}
    borrower=next((work/key for key,_ in SLOTS if (work/key/"damage.sqlite3").is_file() and owns(work/key,who,shelf,lv)),None)
    if borrower is None:raise ValueError(("work does not belong to a verified local numerical shard",who,shelf,lv))
    f=borrower/"damage-actions.sqlite3";guard="vector_yield_before_next_formal_roll"
    def signed():
        with closing(connection(borrower/"damage.sqlite3")) as d:
            return d.execute("""SELECT count(*) FROM current_fixed f JOIN identity i ON f.who=i.id WHERE i.identity=? AND i.shelf=?
                      AND f.level=? AND f.edition=?""",(who,shelf,lv,policy()["edition"])).fetchone()[0]
    before=signed();started=time.time()
    with closing(connection(f,write=True)) as d,d:
        d.execute("""CREATE TABLE IF NOT EXISTS requested_numerical_loan_yield(pid INTEGER PRIMARY KEY,identity TEXT,shelf TEXT,level INTEGER,borrower INTEGER)""")
        d.execute("INSERT OR REPLACE INTO requested_numerical_loan_yield VALUES(?,?,?,?,?)",(pid,who,shelf,lv,slot))
        # calculate() inserts its actor/input *before* asking Node to roll.
        # Previously selected physical results and fixed outcomes have already
        # committed. Block precisely this next setup instead of killing the
        # current dice child, where costly unsaved work might still exist.
        d.execute("""CREATE TRIGGER IF NOT EXISTS vector_yield_before_next_formal_roll BEFORE INSERT ON actor_card
          WHEN EXISTS (SELECT 1 FROM requested_numerical_loan_yield r WHERE r.identity=NEW.identity AND r.shelf=NEW.shelf AND r.level=NEW.level)
          BEGIN SELECT RAISE(ABORT,'DPR_LOAN_YIELDED_BEFORE_THE_NEXT_NEW_NUMERIC_ROLL'); END""")
    try:
        while process(pid)==task[0]:time.sleep(.5)
    finally:
        with closing(connection(f,write=True)) as d,d:
            d.execute("DELETE FROM requested_numerical_loan_yield WHERE pid=? AND borrower=?",(pid,slot))
            if d.execute("SELECT count(*) FROM requested_numerical_loan_yield").fetchone()[0]==0:
                d.execute("DROP TRIGGER IF EXISTS vector_yield_before_next_formal_roll")
                d.execute("DROP TABLE requested_numerical_loan_yield")
    after=signed()
    if after<before:raise ValueError(("numerical fixed inputs diminished across a clean release",before,after))
    with closing(sqlite3.connect(work/"pc-cohorts.sqlite3",timeout=60)) as claims,claims:
        claims.execute("""UPDATE unit SET state='yielded at fixed transaction boundary',updated=? WHERE identity=? AND shelf=? AND level=? AND pid=? AND birth=?
                         AND state IN ('failed','running')""",(time.time(),who,shelf,lv,pid,task[0]))
    answer={"source":who,"shelf":shelf,"level":lv,"borrowed_core":slot,"former_pid":pid,"earlier_fixed":before,"confirmed_fixed_after":after,
            "elapsed":time.time()-started,"no_current_numeric_child_terminated":True,"next_worker_may_resume_same_paid_card":True}
    atomic(work/f"loan-{slot}-released.json",json.dumps(answer,ensure_ascii=False,indent=2).encode())
    return answer

def owns(folder,who,shelf,level):
    with closing(connection(folder/"damage.sqlite3")) as d:
        r=d.execute("SELECT base FROM identity WHERE identity=? AND shelf=?",(who,shelf)).fetchone()
    home=slot_for(who,r[0],level,shelf) if r else None
    return home is not None and folder.name==SLOTS[home][0]

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--work",type=Path,required=True);p.add_argument("--cpu",type=int,required=True)
    a=p.parse_args();print(json.dumps(cutoff(a.work,a.cpu),ensure_ascii=False))
