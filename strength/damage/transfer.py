"""Ship completed PC commits to the FLOW coordinator, never asking another host to solve them again."""
from __future__ import annotations
import argparse,ctypes,json,os,sqlite3,subprocess,time
from contextlib import closing
from pathlib import Path
from .store import ROOT,connection
from .assignment import policy
from .handoff import export,atomic

REMOTE=os.environ.get("DND5R_WORKER_ROOT",".cache/dnd5r-strength/workspace")+"/tmp/strength-vectors/stage/damage-work/pc-incoming"
HOST=os.environ.get("DND5R_WORKER_HOST","dnd5r-worker")
def scan(work):
    ver=policy()["edition"]
    for folder in work.iterdir():
        if not (folder/"dispatch.json").is_file() or not (folder/"damage.sqlite3").is_file():continue
        with closing(connection(folder/"damage.sqlite3")) as db:
            levels=list(db.execute("""SELECT i.identity,i.shelf,c.level FROM current_cell v JOIN cell c ON c.id=v.cell
                                      JOIN identity i ON i.id=c.who WHERE v.edition=? GROUP BY i.identity,i.shelf,c.level""",(ver,)))
        for k,s,lv in levels:export(folder,k,s,lv,ver)

def upload(work,db):
    done={r[0] for r in db.execute("SELECT k FROM uploaded")}
    options=[]
    for p in work.glob("*/exports/*.json.gz"):
        key=p.name[:64]
        if key not in done:options.append((p,key))
    if not options:return 0
    options=sorted(options,key=lambda z:z[0].stat().st_mtime)[:32]
    commands=[]
    for path,key in options:
        dst=REMOTE+"/"+path.name
        commands.append('put "'+path.resolve().as_posix()+'" "'+dst+'.partial"')
        commands.append('rename "'+dst+'.partial" "'+dst+'"')
    command=["sftp","-q","-b","-","-l","24576","-o","BatchMode=yes","-o","StrictHostKeyChecking=yes","-o","ConnectTimeout=8",HOST]
    r=subprocess.run(command,input=("\n".join(commands)+"\n").encode(),stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    if r.returncode:raise OSError(r.stderr.decode(errors='replace')[-360:])
    with db:db.executemany("INSERT OR IGNORE INTO uploaded VALUES(?,?,?)",((k,path.stat().st_size,time.time()) for path,k in options))
    return len(options)

def progress(path,document):
    # A temporarily sharing-locked status display is never a reason to abandon
    # already signed measurements or the idempotent transport ledger.
    try:atomic(path,json.dumps(document,ensure_ascii=False,indent=2).encode())
    except OSError as e:print("status file unavailable; transport continues",str(e),flush=True)

def serve(work):
    import msvcrt
    work=Path(work).resolve();work.mkdir(exist_ok=True,parents=True)
    with (work/"transfer.lock").open("a+b") as lock:
        if not lock.tell():lock.write(b"0");lock.flush()
        lock.seek(0)
        try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:return
        from .pc_claims import process
        progress(work/"transfer.lease.json",{"pid":os.getpid(),"birth":process(os.getpid()),"started":time.time()})
        try:return _serve(work)
        finally:lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)

def _serve(work):
    work=Path(work).resolve();work.mkdir(exist_ok=True,parents=True)
    db=sqlite3.connect(work/"transfer.sqlite3",timeout=60)
    db.execute("CREATE TABLE IF NOT EXISTS uploaded(k TEXT PRIMARY KEY, bytes INTEGER NOT NULL, at REAL NOT NULL) WITHOUT ROWID")
    try:
        start=subprocess.run(["ssh","-o","BatchMode=yes","-o","StrictHostKeyChecking=yes",HOST,"mkdir -p "+REMOTE],capture_output=True)
        if start.returncode:raise OSError("FLOW unavailable; completed packets remain local")
        scan(work)
        stamp=work/"transfer.state.json"
        while True:
            try:
                while upload(work,db):pass
                count,size=db.execute("SELECT count(*),coalesce(sum(bytes),0) FROM uploaded").fetchone()
                progress(stamp,{"at":time.time(),"packets":count,"bytes":size,"state":"waiting for new immutable exports"})
            except OSError as exc:
                progress(stamp,{"at":time.time(),"state":"waiting for FLOW; no duplicate computation","error":str(exc)})
            try:states=[json.loads(x.read_text("utf8")) for x in work.glob("*/dispatch.json")]
            except (OSError,ValueError):states=[]
            if len(states)==4 and all(x.get("finished") is True for x in states):
                if not upload(work,db):return
            time.sleep(15)
    finally:db.close()
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--work",type=Path,required=True);args=p.parse_args()
    if os.name=="nt":
        import ctypes
        k=ctypes.windll.kernel32;k.SetPriorityClass(k.GetCurrentProcess(),0x4000)
    serve(args.work)
