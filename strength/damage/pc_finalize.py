"""Complete the PC export after its licensed part of the common roster has signed."""
from contextlib import closing
import argparse
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
from .assignment import SLOTS,policy,slot_for
from .pc_claims import process
from .handoff import atomic
from .seal import scope_cells,check_named
from .source_revision import needed,proven
from .store import ROOT,connection,digest

def check(source,work,*,include_named=True):
    ed=policy()["edition"]
    with closing(connection(source/"damage.sqlite3")) as db:cells,people=scope_cells(source,db)
    expected={k:(info,slot_for(info[1],info[5],info[3],info[2])) for k,info in cells.items() if slot_for(info[1],info[5],info[3],info[2]) is not None}
    signed=set();stale=[]
    for index,(name,_) in enumerate(SLOTS):
        f=work/name/"damage.sqlite3"
        if not f.is_file():continue
        with closing(connection(f)) as db:
            has=db.execute("SELECT 1 FROM sqlite_master WHERE name='active_source_lane'").fetchone()
            for cell,proof in db.execute("SELECT cell,proof FROM current_cell WHERE edition=?",(ed,)):
                if cell not in expected:raise ValueError(("PC signed a FLOW-owned physical observation",name,cell))
                info,slot=expected[cell]
                if slot!=index:raise ValueError(("PC receipt stored under another assigned cohort",name,cell,slot))
                revision=needed(info[1],info[3])
                if revision and (not has or not proven(db,ed,cell,revision)):
                    stale.append(info[1:5]);continue
                signed.add(cell)
    lost=set(expected)-signed
    named=check_named(work/"named") if include_named else None
    geom={k:len(list((work/"geometry"/k).glob("*.json"))) for k in ("pending","running","failed")}
    return {"complete":not lost and (named is None or named["complete"]) and not any(geom.values()),"expected":len(expected),"signed":len(signed),"missing":len(lost),"geometry":geom,
            "stale_sources":len(stale),"affected_pc_seats":sorted({expected[i][1] for i in lost}),
            "first_missing":[expected[i][0][1:5] for i in sorted(lost)[:10]],"named":named}

def active(work):
    path=work/"pc-cohorts.sqlite3"
    if not path.is_file():return []
    with closing(connection(path)) as db:
        return [(r["identity"],r["level"],r["pid"]) for r in db.execute("SELECT * FROM unit WHERE state='running'")
                    if process(r["pid"])==r["birth"]]

def ensure_sender(work):
    lease=work/"transfer.lease.json";state=work/"transfer.state.json"
    if lease.is_file():
        try:
            r=json.loads(lease.read_bytes())
            if process(r["pid"])==r["birth"]:return
        except (OSError,ValueError,KeyError):pass
    if state.is_file() and time.time()-state.stat().st_mtime<240:return
    subprocess.Popen([sys.executable,"-Bu","-m","strength.damage.transfer","--work",str(work)],creationflags=subprocess.CREATE_NO_WINDOW)


def class_state(work):
    stamps=[];count=0
    for name,_ in SLOTS:
        src=work/name;f=src/"damage.sqlite3"
        if not f.is_file():continue
        with closing(connection(f)) as db:
            count+=db.execute("SELECT count(*) FROM current_cell WHERE edition=?",(policy()["edition"],)).fetchone()[0]
        for file in sorted(src.glob("damage*.sqlite3*")):
            if file.name.endswith("-shm"):continue
            try:s=file.stat()
            except FileNotFoundError:continue
            stamps.append((name,file.name,s.st_size,s.st_mtime_ns))
    return count,digest(stamps)


def prepare_phase(source,work,phase,signature):
    from .artifacts import snapshot
    if phase=="classes":
        decision=check(source,work,include_named=False)
        if not decision["complete"] or active(work) or class_state(work)[1]!=signature:return False
    else:
        named=check_named(work/"named");decision={"named":named,"complete":named["complete"]}
        if not named["complete"] or named["ordered_sha256"]!=signature:return False
    dest=work/("final-"+phase);assets=snapshot(work,dest,verified_source_grid=True,phase=phase,signature=signature)
    if phase=="classes" and class_state(work)[1]!=signature:return False
    atomic(dest/"prepared.json",json.dumps({"signature":signature,"files":len(assets["files"]),"phase":phase,
           "physical_manifest":digest(assets),"scope":decision},ensure_ascii=False,indent=2).encode());return True


def deliver(work,phase,signature):
    from .artifacts import upload
    import ctypes
    from ctypes import wintypes
    # Compression and rate-limited I/O share the previous low-priority transport
    # CPU. A blocked TCP write or a remote verification must not hold a physics slot.
    win=ctypes.windll.kernel32;win.GetCurrentProcess.restype=wintypes.HANDLE
    win.SetPriorityClass.argtypes=(wintypes.HANDLE,wintypes.DWORD);win.SetProcessAffinityMask.argtypes=(wintypes.HANDLE,ctypes.c_size_t)
    process_handle=win.GetCurrentProcess();win.SetPriorityClass(process_handle,0x40);win.SetProcessAffinityMask(process_handle,1<<14)
    dest=work/("final-"+phase);f=dest/"prepared.json"
    if not f.is_file():return False
    proof=json.loads(f.read_bytes())
    if proof["signature"]!=signature or digest(json.loads((dest/"damage-extra-sources.json").read_bytes()))!=proof["physical_manifest"]:return False
    if phase=="classes" and class_state(work)[1]!=signature:return False
    upload(dest)
    if phase=="classes" and class_state(work)[1]!=signature:return False
    atomic(work/(phase+"-sources-installed.json"),json.dumps({**proof,"at":time.time()},ensure_ascii=False,indent=2).encode());return True


def published(work,phase,signature):
    path=work/(phase+"-sources-installed.json")
    return path.is_file() and json.loads(path.read_bytes()).get("signature")==signature


def send_one(source,work,phase,sig):
    if published(work,phase,sig):return True
    cmd=[sys.executable,"-B","-m","strength.windows_cpu","--tag","orchestration","--slots","1","--wait","1800","--",
         sys.executable,"-Bu","-m","strength.damage.pc_finalize","--source",str(source),"--work",str(work),"--phase",phase,"--signature",sig]
    opts=dict(capture_output=True,text=True,encoding="utf8",errors="replace")
    result=subprocess.run(cmd,**opts)
    if not result.returncode:
        result=subprocess.run([sys.executable,"-Bu","-m","strength.damage.pc_finalize","--source",str(source),"--work",str(work),
                               "--deliver",phase,"--signature",sig],**opts)
    if result.returncode and not published(work,phase,sig):
        atomic(work/("retry-"+phase+"-sources.json"),json.dumps({"signature":sig,"returncode":result.returncode,
               "error":(result.stderr or result.stdout)[-4200:],"at":time.time()}).encode())
    return published(work,phase,sig)


def main():
    p=argparse.ArgumentParser();p.add_argument("--source",type=Path,required=True);p.add_argument("--work",type=Path,required=True)
    p.add_argument("--check",action="store_true");p.add_argument("--phase",choices=("classes","named"));p.add_argument("--deliver",choices=("classes","named"));p.add_argument("--signature")
    a=p.parse_args();source=a.source.resolve();work=a.work.resolve()
    if a.check:print(json.dumps(check(source,work),ensure_ascii=False));return
    if a.phase:
        if not a.signature or not os.environ.get("DND5R_VECTOR_CPU_MASK"):raise RuntimeError("source export needs a genuine native CPU lease")
        prepare_phase(source,work,a.phase,a.signature);return
    if a.deliver:
        if not a.signature or os.name!="nt":raise RuntimeError("signed PC evidence handoff requires its original native workspace")
        deliver(work,a.deliver,a.signature);return
    status=work/"finalization.json";attempts={}
    atomic(work/'finalizer.lease.json',json.dumps({'pid':os.getpid(),'birth':process(os.getpid()),'started':time.time()}).encode())
    with closing(connection(source/"damage.sqlite3")) as db:
        expected,_=scope_cells(source,db)
    from .allocations import active as grants
    previous=None
    while True:
        assigned=tuple(sorted(v['proof'] for v in grants(fresh=True).values()))
        if previous!=assigned:
            target=sum(slot_for(r[1],r[5],r[3],r[2]) is not None for r in expected.values());previous=assigned
        if assigned:
            from .cross_host import sync_returns
            try:sync_returns(source)
            except (OSError,subprocess.SubprocessError) as exc:
                atomic(work/'cross-host-return-wait.json',json.dumps({'at':time.time(),'error':str(exc)}).encode())
        ensure_sender(work)
        ctrl=ROOT/"tmp/strength-vectors/execution-policy.json"
        if not json.loads(ctrl.read_text("utf8")).get("new_local_cpu_workers") or (work/"finalization.pause").exists():return
        count,sig=class_state(work)
        if count>=target and not active(work):send_one(source,work,"classes",sig)
        states=[json.loads((work/n/"dispatch.json").read_text("utf8")) for n,_ in SLOTS if (work/n/"dispatch.json").is_file()]
        if len(states)<4 or any(v.get("pid") and process(v["pid"]) is not None for v in states) or active(work):
            time.sleep(45);continue
        check_cmd=[sys.executable,"-B","-X","utf8","-m","strength.damage.pc_finalize","--source",str(source),"--work",str(work),"--check"]
        decision=json.loads(subprocess.check_output(check_cmd))
        atomic(status,json.dumps({**decision,"at":time.time()},ensure_ascii=False,indent=2).encode())
        if not decision["complete"]:
            # Old .finished counters alone cannot discharge a complex source
            # reprice. Reopen only the missing institutional owner, backed by
            # the same cross-host key and previous partial transactions.
            slots=set(decision["affected_pc_seats"])
            if not decision["named"]["complete"]:slots.update((0,3))
            stamp=(decision["signed"],decision["named"].get("accepted",0),max(p.stat().st_mtime_ns for p in Path(__file__).parent.glob("*.py")))
            for slot in slots:
                old,n=attempts.get(slot,(None,0));n=n+1 if old==stamp else 1;attempts[slot]=(stamp,n)
                if n>2:continue
                subprocess.Popen([sys.executable,"-m","strength.windows_cpu","--tag","dpr","--slots","1","--wait","86400","--",
                    sys.executable,"-Bu","-X","utf8","-m","strength.damage.pc_worker","--source",str(source),"--work",str(work),"--slot",str(slot)],
                    creationflags=subprocess.CREATE_NO_WINDOW)
            time.sleep(55);continue
        from .transfer import scan,upload
        try:
            scan(work)
            with closing(sqlite3.connect(work/"transfer.sqlite3",timeout=100)) as db:
                while upload(work,db):pass
        except (OSError,subprocess.SubprocessError) as err:
            atomic(work/"retry-last-numeric-packets.json",json.dumps({"error":repr(err),"at":time.time()}).encode())
            time.sleep(45);continue
        if not published(work,"classes",class_state(work)[1]) or not send_one(source,work,"named",decision["named"]["ordered_sha256"]):
            time.sleep(45);continue
        receipts=[json.loads((work/(phase+"-sources-installed.json")).read_bytes()) for phase in ("classes","named")]
        atomic(status,json.dumps({**decision,"stage":"all PC extra source shards installed on FLOW","extra_shards":sum(r["files"] for r in receipts),"at":time.time()},ensure_ascii=False,indent=2).encode())
        if assigned and not all((source/'damage-work/cross-host/both-verified'/(h+'.json')).is_file() for h in assigned):
            time.sleep(45);continue
        return
if __name__=="__main__":main()
