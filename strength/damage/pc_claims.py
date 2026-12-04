"""A PC seat may lend an idle core only to an unsigned PC-owned cohort, never to FLOW work."""
from contextlib import closing
import ctypes as c
from ctypes import wintypes as w
import os
from pathlib import Path
import sqlite3
import time
from .assignment import SLOTS
from .store import connection
from .source_revision import needed

def process(pid):
    if os.name!="nt":return None
    k=c.windll.kernel32;k.OpenProcess.argtypes=(w.DWORD,w.BOOL,w.DWORD);k.OpenProcess.restype=w.HANDLE
    k.GetProcessTimes.argtypes=(w.HANDLE,*([c.POINTER(w.FILETIME)]*4));k.CloseHandle.argtypes=(w.HANDLE,)
    k.WaitForSingleObject.argtypes=(w.HANDLE,w.DWORD)
    h=k.OpenProcess(0x101000,False,pid)
    if not h:return None
    try:
        if k.WaitForSingleObject(h,0)!=258:return None
        fields=[w.FILETIME() for i in range(4)]
        if not k.GetProcessTimes(h,*(c.byref(v) for v in fields)):return None
        return (fields[0].dwHighDateTime<<32)|fields[0].dwLowDateTime
    finally:k.CloseHandle(h)

class Claims:
    def __init__(self,work,slot,edition):
        self.work=Path(work);self.slot=slot;self.edition=edition
        self.db=sqlite3.connect(self.work/"pc-cohorts.sqlite3",timeout=60,isolation_level=None)
        self.db.executescript("""PRAGMA journal_mode=WAL;
          CREATE TABLE IF NOT EXISTS consumer(slot INTEGER PRIMARY KEY,pid INTEGER NOT NULL,birth INTEGER NOT NULL);
          CREATE TABLE IF NOT EXISTS unit(edition TEXT,identity TEXT,shelf TEXT,level INTEGER,rule TEXT,slot INTEGER,pid INTEGER,birth INTEGER,
            state TEXT,updated REAL,PRIMARY KEY(edition,identity,shelf,level,rule)) WITHOUT ROWID;""")
        self.pid=os.getpid();self.birth=process(self.pid)
        if self.birth is None:raise RuntimeError("unverified Windows worker")
        self.db.execute("INSERT OR REPLACE INTO consumer VALUES(?,?,?)",(slot,self.pid,self.birth))

    def cooperative(self,slot):
        row=self.db.execute("SELECT pid,birth FROM consumer WHERE slot=?",(slot,)).fetchone()
        return bool(row and process(row[0])==row[1])

    def enrolled(self,slot):
        return bool(self.db.execute("SELECT 1 FROM consumer WHERE slot=?",(slot,)).fetchone())

    def completed(self,k):
        who,shelf,lv=k;rule=needed(who,lv)
        for name,_ in SLOTS:
            f=self.work/name/"damage.sqlite3"
            if not f.is_file():continue
            with closing(connection(f)) as db:
                try:
                    join="JOIN active_source_lane a ON a.cell=v.cell AND a.edition=v.edition AND a.proof=v.proof AND a.rule=?" if rule else ""
                    n=db.execute("""SELECT count(*) FROM current_cell v JOIN cell c ON v.cell=c.id JOIN identity i ON i.id=c.who
                      """+join+" WHERE v.edition=? AND i.identity=? AND i.shelf=? AND c.level=?",((*([rule] if rule else []),self.edition,who,shelf,lv))).fetchone()[0]
                except sqlite3.OperationalError as exc:
                    if "no such table:" in str(exc):continue
                    raise
                if n==6:return True
        return False

    def take(self,k,assigned,*,audit=False):
        from .allocations import grant,reserved
        if reserved(*k):return False
        transferred=grant(*k)
        # The original producer must have enrolled in this same ledger. Once
        # it retires, its remaining free cases still use the exclusive unit row.
        if assigned!=self.slot and not self.enrolled(assigned) and not audit and not (transferred and transferred['receiver']=='NERO-PC' and transferred['pc_slot']==assigned):return False
        done=self.completed(k)
        if (done and not audit) or (audit and not done):return False
        if not audit:
            from .menu_leases import available
            if not available(self.work/SLOTS[assigned][0],*k):return False
        who,shelf,level=k;rule=needed(who,level) or "";key=(self.edition,who,shelf,level,rule);self.db.execute("BEGIN IMMEDIATE")
        try:
            if reserved(*k):self.db.rollback();return False
            rows=self.db.execute("SELECT pid,birth FROM unit WHERE edition=? AND identity=? AND shelf=? AND level=? AND state='running'",key[:4])
            pending=any(process(pid)==birth for pid,birth in rows)
            if not pending:
                self.db.execute("INSERT OR REPLACE INTO unit VALUES(?,?,?,?,?,?,?,?,?,?)",(*key,self.slot,self.pid,self.birth,"running",time.time()))
            self.db.commit();return not pending
        except BaseException:self.db.rollback();raise

    def finish(self,k,result):
        who,shelf,lv=k;rule=needed(who,lv) or ""
        self.db.execute("UPDATE unit SET state=?,updated=? WHERE edition=? AND identity=? AND shelf=? AND level=? AND rule=? AND pid=? AND birth=?",
                        (result,time.time(),self.edition,who,shelf,lv,rule,self.pid,self.birth))
    def close(self):self.db.close()
