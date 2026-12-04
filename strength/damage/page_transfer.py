"""Pre-position immutable content blocks of the growing evidence catalogs; install only a verified final snapshot."""
from __future__ import annotations
from contextlib import closing,contextmanager
from pathlib import Path
import argparse
import hashlib
import io
import json
import os
import shlex
import sqlite3
import struct
import subprocess
import tempfile
import time
import zlib
from .store import ROOT,file_sha,connection,digest
from .artifacts import SSH,BASE,STAGE
from .handoff import atomic

BLOCK=64*1024
PACK=12*1024**2
LOCAL=ROOT/"tmp/strength-vectors/pc-production/page-transfer"
REMOTE=ROOT/"tmp/strength-vectors/stage/damage-work/pc-pages"
TARGET=BASE+"/"+STAGE+"/damage-work/pc-pages"
HEADER=struct.Struct(">32sII")

class PreseedStopped(Exception):
    pass

def final_active():
    """Give a live final archive priority. One delivered phase does not close the other phase's cache."""
    marker=LOCAL/'finalizing'
    try:
        written=marker.stat().st_mtime
        value=marker.read_bytes()
    except FileNotFoundError:return False
    try:owner=json.loads(value)
    except ValueError:
        # Older two-phase publishers left a permanent marker. Their actual,
        # timestamped receipt proves the corresponding transfer has released it.
        for phase in ('classes','named'):
            receipt=LOCAL.parent/(phase+'-sources-installed.json')
            if receipt.is_file():
                data=json.loads(receipt.read_bytes())
                if data.get('phase')==phase and data.get('at',0)>=written:return False
        return True
    from .pc_claims import process
    return process(owner['pid'])==owner['birth'] if os.name=='nt' else Path('/proc',str(owner['pid'])).is_dir()

@contextmanager
def transport_slot(name,*,wait):
    from .menu_leases import try_lease
    key=digest(('evidence page transport',name));slot=try_lease(LOCAL,key)
    while slot is None and wait:
        time.sleep(.25);slot=try_lease(LOCAL,key)
    try:yield slot is not None
    finally:
        if slot:slot.close()

def entries(data):
    pos=0
    while pos<len(data):
        if len(data)-pos<HEADER.size:raise ValueError("truncated evidence pack header")
        sha,n,size=HEADER.unpack_from(data,pos);pos+=HEADER.size
        if not 0<n<=BLOCK or not 0<size<=BLOCK+1024 or pos+size>len(data):raise ValueError("invalid evidence block size")
        payload=data[pos:pos+size];pos+=size
        raw=zlib.decompress(payload)
        if len(raw)!=n or hashlib.sha256(raw).digest()!=sha:raise ValueError("evidence block checksum")
        yield sha,n,payload

def receive(folder,key):
    if len(key)!=64 or any(x not in "0123456789abcdef" for x in key):raise ValueError("invalid pack ID")
    f=folder/(key+".pack");db=sqlite3.connect(folder/"pages.sqlite3",timeout=90)
    try:
        db.executescript("""PRAGMA journal_mode=WAL; CREATE TABLE IF NOT EXISTS page(k BLOB PRIMARY KEY,n INTEGER NOT NULL,z BLOB NOT NULL) WITHOUT ROWID;
         CREATE TABLE IF NOT EXISTS accepted(k TEXT PRIMARY KEY,number INTEGER NOT NULL) WITHOUT ROWID;""")
        prior=db.execute("SELECT number FROM accepted WHERE k=?",(key,)).fetchone()
        if prior:
            f.unlink(missing_ok=True);return prior[0]
        data=f.read_bytes()
        if hashlib.sha256(data).hexdigest()!=key:raise ValueError("wrong evidence pack")
        number=0
        with db:
            for sha,n,payload in entries(data):
                db.execute("INSERT OR IGNORE INTO page VALUES(?,?,?)",(sha,n,payload));number+=1
            db.execute("INSERT INTO accepted VALUES(?,?)",(key,number))
    finally:db.close()
    f.unlink(missing_ok=True);return number

def remote(action):
    launch="nice -n 15 "
    if action=="install":launch="python3 strength/flow_cpu.py --wait 3600 --tag dpr-source-publish 1 -- "
    command="cd "+shlex.quote(BASE)+" && "+launch+"python3 -B -m strength.damage.page_transfer "+action
    return subprocess.check_output([*SSH,command],timeout=7200 if action=="install" else 900).decode().strip()

def send(path,name):
    if Path(name).name!=name:raise ValueError(name)
    dest=TARGET+"/"+name;part=dest+".receiving"
    b=f'put "{path.resolve().as_posix()}" "{part}"\nrename "{part}" "{dest}"\n'
    subprocess.run(["sftp","-q","-b","-","-l","24576",*SSH[1:]],input=b.encode(),stdout=subprocess.DEVNULL,check=True,timeout=180)

class Sender:
    def __init__(self,folder=LOCAL,*,preparing=False):
        self.folder=folder;folder.mkdir(parents=True,exist_ok=True)
        self.db=sqlite3.connect(folder/"confirmed.sqlite3",timeout=90)
        self.db.execute("CREATE TABLE IF NOT EXISTS page(k BLOB PRIMARY KEY) WITHOUT ROWID");self.db.commit()
        self.known={x[0] for x in self.db.execute("SELECT k FROM page")}
        self.part=io.BytesIO();self.pending=set();self.transmitted=0;self.reused=0;self.preparing=preparing
        subprocess.run([*SSH,"mkdir -p "+shlex.quote(TARGET)],check=True)
    def flush(self):
        raw=self.part.getvalue()
        if not raw:return
        key=hashlib.sha256(raw).hexdigest();file=self.folder/(key+".pack")
        atomic(file,raw)
        for attempt in range(5):
            try:
                send(file,file.name)
                if int(remote("receive "+key))!=len(self.pending):raise ValueError("remote evidence acknowledgment differs")
                break
            except (OSError,subprocess.SubprocessError):
                if attempt==4:raise
                time.sleep(min(30,2**attempt))
        with self.db:self.db.executemany("INSERT OR IGNORE INTO page VALUES(?)",((k,) for k in self.pending))
        self.known.update(self.pending);self.transmitted+=len(raw);self.part=io.BytesIO();self.pending=set()
        file.unlink(missing_ok=True)
        if self.preparing and (final_active() or not local_allowed()):raise PreseedStopped()
    def encode(self,path,*,max_bytes=None):
        chunks=[];size=0;full=hashlib.sha256()
        with path.open("rb") as stream:
            while part:=stream.read(BLOCK if max_bytes is None else min(BLOCK,max(0,max_bytes-size))):
                full.update(part);sha=hashlib.sha256(part).digest();size+=len(part);chunks.append(sha.hex())
                if self.preparing and size%(64<<20)==0 and (final_active() or not local_allowed()):raise PreseedStopped()
                if sha in self.known or sha in self.pending:
                    self.reused+=len(part);continue
                compressed=zlib.compress(part,2);self.pending.add(sha)
                self.part.write(HEADER.pack(sha,len(part),len(compressed)));self.part.write(compressed)
                if self.part.tell()>=PACK:self.flush()
        self.flush()
        return {"name":path.name,"bytes":size,"sha256":full.hexdigest(),"blocks":chunks}
    def close(self):self.db.close()

def materialize(folder,manifest):
    doc=json.loads(manifest.read_bytes());dest=folder.parent/"pc-extra";dest.mkdir(exist_ok=True,parents=True)
    with closing(sqlite3.connect((folder/"pages.sqlite3").resolve().as_uri()+"?mode=ro",uri=True)) as db:
        for entry in doc["files"]:
            name=entry["name"]
            if Path(name).name!=name or not name.startswith("damage-") or not name.endswith(".sqlite3"):raise ValueError(name)
            final=dest/name
            if final.is_file() and final.stat().st_size==entry["bytes"] and file_sha(final)==entry["sha256"]:continue
            temp=dest/(name+".rebuilding");sha=hashlib.sha256()
            with temp.open("wb") as out:
                for value in entry["blocks"]:
                    key=bytes.fromhex(value);row=db.execute("SELECT n,z FROM page WHERE k=?",(key,)).fetchone()
                    if not row:raise ValueError(("missing evidence block",value))
                    raw=zlib.decompress(row[1])
                    if len(raw)!=row[0] or hashlib.sha256(raw).digest()!=key:raise ValueError(("changed stored evidence block",value))
                    out.write(raw);sha.update(raw)
            if sha.hexdigest()!=entry["sha256"] or temp.stat().st_size!=entry["bytes"]:raise ValueError(("rebuilt snapshot differs",name))
            os.replace(temp,final)
    atomic(dest/"damage-extra-sources.json",json.dumps(doc["receipt"],ensure_ascii=False,indent=2).encode())
    from .artifacts import install
    install(folder.parents[1],dest)
    return len(doc["files"])

def missing_blocks(folder,manifest):
    doc=json.loads(manifest.read_bytes());wanted={bytes.fromhex(k) for r in doc["files"] for k in r["blocks"]}
    if not (folder/"pages.sqlite3").is_file():return sorted(k.hex() for k in wanted)
    with closing(sqlite3.connect((folder/"pages.sqlite3").resolve().as_uri()+"?mode=ro",uri=True)) as db:
        present={r[0] for r in db.execute("SELECT k FROM page")}
    return sorted(k.hex() for k in wanted-present)

def final(folder):
    from .pc_claims import process
    receipt=json.loads((folder/"damage-extra-sources.json").read_bytes())
    with transport_slot('final manifest',wait=True):
        owner={'pid':os.getpid(),'birth':process(os.getpid()),'phase':receipt.get('phase','complete'),'signature':receipt.get('signature')}
        atomic(LOCAL/'finalizing',json.dumps(owner).encode())
        try:
            with transport_slot('sender',wait=True):
                return final_snapshot(folder,receipt)
        finally:
            (LOCAL/'finalizing').unlink(missing_ok=True)

def final_snapshot(folder,receipt):
    files=[]
    with closing(Sender()) as tx:
        for row in receipt["files"]:
            got=tx.encode(folder/row["file"])
            if (got["bytes"],got["sha256"])!=(row["size"],row["sha256"]):raise ValueError(("signed final file changed",row["file"]))
            files.append(got)
        manifest=LOCAL/"final.json";atomic(manifest,json.dumps({"files":files,"receipt":receipt},separators=(",",":")).encode())
        send(manifest,"final.json")
        # A previously accepted remote cache can be restored to a different
        # snapshot. Request only the truly missing blocks from the signed files.
        missing={bytes.fromhex(k) for k in json.loads(remote("missing"))}
        if missing:
            tx.known.difference_update(missing)
            with tx.db:tx.db.executemany("DELETE FROM page WHERE k=?",((k,) for k in missing))
            for row in receipt["files"]:tx.encode(folder/row["file"])
            if json.loads(remote("missing")):raise ValueError("the remote evidence cache is still missing signed blocks")
        answer=remote("install")
        if int(answer)!=len(files):raise ValueError("unexpected final number of recovered source files")
        atomic(LOCAL/"final-transfer.json",json.dumps({"sent_compressed_bytes":tx.transmitted,"already_received_raw_bytes":tx.reused,"files":len(files)}).encode())

def local_allowed():
    p=ROOT/"tmp/strength-vectors/execution-policy.json"
    return bool(json.loads(p.read_bytes()).get("new_local_cpu_workers"))

def worthwhile(file):
    report=LOCAL/("preseed-"+file.parent.name+".json")
    if not report.is_file():return True
    previous=json.loads(report.read_bytes())["bytes"]
    return file.stat().st_size>=previous+max(384<<20,previous*.20)

def preseed(work):
    if not local_allowed() or final_active():return
    with transport_slot('sender',wait=False) as held:
        if held and not final_active():preseed_files(work)

def preseed_files(work):
    with closing(Sender(preparing=True)) as tx:
        # Individual transport blocks need only be byte-exact. The authoritative
        # SQLite snapshot is taken and checked at final publication. A capped
        # read of the growing file warms its immutable overflow/data pages
        # without making a second multi-gigabyte live database copy.
        for file in sorted(work.glob("*/damage-actions.sqlite3"),key=lambda f:-f.stat().st_size):
            if final_active() or not local_allowed():return
            if not worthwhile(file):continue
            size=file.stat().st_size
            try:manifest=tx.encode(file,max_bytes=size)
            except PreseedStopped:return
            atomic(LOCAL/("preseed-"+file.parent.name+".json"),json.dumps({"file":str(file),"bytes":manifest["bytes"],
                   "observed_prefix_sha256":manifest["sha256"],"role":"transport cache only; the final full snapshot is independently authenticated",
                   "blocks":len(manifest["blocks"]),"sent":tx.transmitted,"reused":tx.reused,"completed_at":time.time()}).encode())

def watch(work,prior_pid):
    from .pc_claims import process
    initial=process(prior_pid) if prior_pid else None
    while initial and process(prior_pid)==initial:time.sleep(50)
    with transport_slot('watcher',wait=False) as held:
        if held:watch_phases(work)

def watch_phases(work):
    while not (LOCAL/"pause").is_file():
        status=work/'finalization.json'
        if status.is_file():
            saved=json.loads(status.read_bytes())
            if saved.get('stage')=='all PC extra source shards installed on FLOW' and saved.get('complete'):return
        candidates=list(work.glob("*/damage-actions.sqlite3"))
        if local_allowed() and not final_active() and any(worthwhile(f) for f in candidates):
            try:preseed(work)
            except (OSError,subprocess.SubprocessError) as e:
                atomic(LOCAL/"retry.json",json.dumps({"error":str(e),"at":time.time()}).encode())
        for _ in range(10):
            if (LOCAL/"pause").is_file():return
            time.sleep(55)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("op",choices=("preseed","watch","receive","missing","install","final"));p.add_argument("key",nargs="?")
    a=p.parse_args()
    if a.op in ("preseed","watch","final") and os.name=="nt":
        import ctypes
        from ctypes import wintypes
        k=ctypes.windll.kernel32;k.GetCurrentProcess.restype=wintypes.HANDLE;k.SetPriorityClass.argtypes=(wintypes.HANDLE,wintypes.DWORD)
        k.SetProcessAffinityMask.argtypes=(wintypes.HANDLE,ctypes.c_size_t);h=k.GetCurrentProcess();k.SetPriorityClass(h,0x40);k.SetProcessAffinityMask(h,1<<14)
    if a.op=="receive":print(receive(REMOTE,a.key))
    elif a.op=="missing":print(json.dumps(missing_blocks(REMOTE,REMOTE/"final.json")))
    elif a.op=="install":print(materialize(REMOTE,REMOTE/"final.json"))
    elif a.op=="preseed":preseed(ROOT/"tmp/strength-vectors/pc-production")
    elif a.op=="watch":watch(ROOT/"tmp/strength-vectors/pc-production",int(a.key) if a.key else None)
    else:final(Path(a.key))
