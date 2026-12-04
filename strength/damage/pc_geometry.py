"""Reprice a previously signed PC cohort only when its realized source opportunity was different."""
import json
import os
from pathlib import Path
import traceback
import subprocess
import time
import sys
import shlex
from .assignment import SLOTS,policy,slot_for
from .geometry_audit import validate
from .handoff import atomic,export
from .store import connection,digest
from contextlib import closing

def install(work,source,entries):
    work=Path(work);source=Path(source);root=work/"geometry";batches={}
    with closing(connection(source/"damage.sqlite3")) as db:
        for who,shelf,lv,lane,profile,measurement,menu in entries:
            cls=db.execute("SELECT base FROM identity WHERE identity=? AND shelf=?",(who,shelf)).fetchone()[0];slot=slot_for(who,cls,lv,shelf)
            if slot is None:raise ValueError(("FLOW job was sent to PC",who,shelf,lv))
            batches.setdefault((who,shelf,lv,slot),[]).append((lane,profile,measurement,menu))
    for (who,shelf,lv,slot),rows in batches.items():
        req={"who":who,"shelf":shelf,"level":lv,"slot":slot,"rows":sorted(rows)}
        name=digest(req)+".json"
        if not any((root/group/name).exists() for group in ("pending","running","complete","failed")):
            atomic(root/"pending"/name,json.dumps(req,ensure_ascii=False).encode())
    return len(batches)

def one(source,work,claims):
    root=Path(work)/"geometry";ed=policy()["edition"]
    for f in sorted((root/"pending").glob("*.json")):
        try:r=json.loads(f.read_bytes())
        except FileNotFoundError:continue
        who,shelf,lv,slot=r["who"],r["shelf"],r["level"],r["slot"];key=who,shelf,lv
        if not claims.take(key,slot,audit=True):continue
        running=root/"running"/f.name;running.parent.mkdir(exist_ok=True)
        try:os.replace(f,running)
        except FileNotFoundError:claims.finish(key,"signed");continue
        r["pid"]=os.getpid();atomic(running,json.dumps(r,ensure_ascii=False).encode())
        try:
            cache=Path(work)/SLOTS[slot][0]
            report=validate(cache,who,shelf,lv,r["rows"],source_root=source)
            if report["corrected"]:export(cache,who,shelf,lv,ed)
            dest=root/"complete"/f.name
            atomic(dest,json.dumps({"request":r,"result":report},ensure_ascii=False).encode());claims.finish(key,"signed")
        except Exception as exc:
            atomic(root/"failed"/f.name,json.dumps({"request":r,"error":repr(exc),"traceback":traceback.format_exc()},ensure_ascii=False).encode());claims.finish(key,"failed")
        running.unlink(missing_ok=True);return True
    return False

def synchronize(source,work):
    from .artifacts import SSH,BASE,STAGE
    root=work/"geometry";root.mkdir(exist_ok=True,parents=True)
    remote=BASE+"/"+STAGE+"/damage-work/geometry-audits"
    code="from pathlib import Path;import json;f=Path("+repr(remote+"/pc-needed.json")+"); print(json.dumps({'needed':json.loads(f.read_bytes()) if f.is_file() else [],'finished':Path("+repr(BASE+"/"+STAGE+"/damage-manifest.json")+").is_file()}))"
    data=json.loads(subprocess.check_output([*SSH,"python3 -c "+shlex.quote(code)],timeout=40))
    install(work,source,data["needed"])
    done=root/"sent";done.mkdir(exist_ok=True)
    files=[f for f in (root/"complete").glob("*.json") if not (done/f.name).exists()]
    if files:
        subprocess.run([*SSH,"mkdir -p "+shlex.quote(remote+"/pc-reports")],check=True)
        batch=[]
        for f in files:
            destination=remote+"/pc-reports/"+f.name
            batch.extend((f'put "{f.resolve().as_posix()}" "{destination}.part"',f'rename "{destination}.part" "{destination}"'))
        subprocess.run(["sftp","-q","-b","-","-l","16384",*SSH[1:]],input=("\n".join(batch)+"\n").encode(),check=True,stdout=subprocess.DEVNULL,timeout=90)
        for f in files:atomic(done/f.name,b"delivered\n")
    return data["finished"]

def main():
    import argparse
    from .store import ROOT
    p=argparse.ArgumentParser();p.add_argument("--source",type=Path,required=True);p.add_argument("--work",type=Path,required=True)
    p.add_argument("--drain",action="store_true");a=p.parse_args();source=a.source.resolve();work=a.work.resolve()
    if a.drain:
        if not os.environ.get("DND5R_VECTOR_CPU_MASK"):raise RuntimeError("requires a licensed actual PC worker")
        from .source_snapshot import pin
        pin()
        from .pc_claims import Claims
        from .pc_geometry import one
        c=Claims(work,30,policy()["edition"])
        try:
            while one(source,work,c):pass
        finally:c.close()
        return
    while not (work/"geometry.pause").exists():
        try:
            if synchronize(source,work):return
            pend=any((work/"geometry/pending").glob("*.json"))
            cfg=json.loads((ROOT/"tmp/strength-vectors/execution-policy.json").read_text("utf8"))
            if pend and cfg.get("new_local_cpu_workers"):
                # One spare native DPR slot only. A nonzero exit due to a busy
                # physical lease leaves every ticket in place for live helpers.
                subprocess.run([sys.executable,"-m","strength.windows_cpu","--tag","dpr","--slots","1","--wait","0","--",
                        sys.executable,"-Bu","-m","strength.damage.pc_geometry","--source",str(source),"--work",str(work),"--drain"],
                       capture_output=True)
        except (OSError,subprocess.SubprocessError) as err:
            atomic(work/"geometry/transfer-wait.json",json.dumps({"error":str(err),"at":time.time()}).encode())
        time.sleep(180)
if __name__=="__main__":main()
