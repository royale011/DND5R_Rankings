"""Use released FLOW physical slots for still-unclaimed work in another FLOW partition."""
from contextlib import closing
from pathlib import Path
import argparse
import json
import os
import subprocess
import sys
import time

from .assignment import policy,slot_for
from .handoff import atomic
from .store import ROOT,LANES,connection,digest


def directory(root):
    return Path(root)/"damage-work/flow-lending"


def allowance(root):
    path=directory(root)/"allowance.json"
    if not path.is_file():return 0,None
    grant=json.loads(path.read_bytes())
    if grant["edition"]!=policy()["edition"] or time.time()>grant["expires"]:return 0,None
    return grant["physical_slots"],grant["worklist"]


def may_continue(root,slot):
    if (Path(root)/"damage-work/postflight.pause").exists():return False
    if any((Path(root)/"damage-work").glob("queue-*/pause.request")):return False
    return 0<=slot<allowance(root)[0]


def listed(root,code):
    if not code:return []
    if not isinstance(code,str) or len(code)!=64 or any(c not in "0123456789abcdef" for c in code):
        raise ValueError("invalid signed FLOW worklist key")
    entries=json.loads((directory(root)/(code+".json")).read_bytes())
    if digest((policy()["edition"],entries))!=code:raise ValueError("changed signed FLOW worklist")
    return entries


def unit(slot):return f"dnd5r-strength-damage-share-{slot:02d}"


def configure(root,slots,cases=(),*,launch=True):
    """The destination is the same physical database and the same per-individual lease."""
    root=Path(root);folder=directory(root);grant=folder/"allowance.json"
    if not slots and (not grant.is_file() or not json.loads(grant.read_bytes())["physical_slots"]):return []
    now=time.time();cases=sorted({tuple(case) for case in cases},key=lambda c:(-c[2],c[3],c[0],c[1]))[:1024]
    slots=min(max(0,slots),len(cases),16)
    key=digest((policy()["edition"],cases)) if slots else None
    if key:
        file=folder/(key+".json")
        if not file.exists():atomic(file,json.dumps(cases,ensure_ascii=False,separators=(",",":")).encode())
    atomic(grant,json.dumps({"edition":policy()["edition"],"physical_slots":slots,"worklist":key,
                            "expires":now+360,"at":now}).encode())
    if not launch:return []
    from .postflight import active
    started=[]
    for i in range(slots):
        name=unit(i)
        if active(name):continue
        args=["systemd-run","--user","--collect","--unit="+name,"--working-directory="+str(ROOT),
              "--setenv=DND5R_FLOW_SPARE_SLOT="+str(i),sys.executable,"strength/flow_cpu.py","--wait","45",
              "--tag","dpr-share","1","--",sys.executable,"-Bu","-m","strength.damage.flow_lending",str(root),str(i)]
        ran=subprocess.run(args,capture_output=True,text=True)
        if ran.returncode and not active(name):raise RuntimeError((name,ran.stderr))
        started.append(name)
    return started


def available(keys,done,live_cases=(),live_classes=()):
    seen=set();hot=set(live_cases);working=set(live_classes)
    for cell in keys.keys()-done:
        _,name,shelf,lv,lane,cls,_=keys[cell]
        # A newly signed lane and a paired calibration identity receive exactly
        # the same host/roster restrictions as the ordinary publishing queue.
        if slot_for(name,cls,lv,shelf) is None and (name,lv) not in hot:seen.add((name,shelf,lv,cls))
    cold={r for r in seen if (r[3],r[2]) not in working}
    # When every remaining class is already in flight, other people in the
    # same class still have their own independent exclusive physical leases.
    return cold if len(cold)>=16 else seen


def signed(db,who,shelf,level):
    rows=dict(db.execute("""SELECT c.lane,v.proof FROM current_cell v JOIN cell c ON c.id=v.cell
        JOIN identity i ON i.id=c.who WHERE i.identity=? AND i.shelf=? AND c.level=? AND v.edition=?""",
        (who,shelf,level,policy()["edition"])))
    return rows if set(rows)==set(LANES) else None


def work(root,slot):
    from .cohort_lock import claim
    from .source_snapshot import entry,pin
    if os.name!="posix" or os.environ.get("DND5R_FLOW_SPARE_SLOT")!=str(slot):raise RuntimeError("missing released FLOW slot")
    cpus=os.environ.get("DND5R_FLOW_PHYSICAL_CPUS","").split(",")
    if len(cpus)!=1 or not cpus[0].isdigit() or os.sched_getaffinity(0)!={int(cpus[0])}:
        raise RuntimeError("a lent FLOW worker needs exactly one physical core")
    root=Path(root);folder=directory(root);seen=set();edition=policy()["edition"]
    while may_continue(root,slot):
        _,code=allowance(root)
        if not code:return
        entries=listed(root,code)
        found=False
        for case in sorted(entries,key=lambda c:digest((slot,c))):
            if not may_continue(root,slot):return
            who,shelf,lv,cls=case;key=digest((edition,*case));bundle=pin()
            if key in seen or (folder/"errors"/(key+"-"+bundle+".json")).is_file():continue
            seen.add(key)
            if slot_for(who,cls,lv,shelf) is not None:continue
            with claim(root,who,shelf,lv,edition) as held:
                if not held:continue
                with closing(connection(root/"damage.sqlite3")) as db:
                    if signed(db,who,shelf,lv):continue
                started=time.time();receipt={"case":case,"edition":edition,"worklist":code,"pid":os.getpid(),"slot":slot,
                                             "physical_cpu":int(cpus[0]),"source_bundle":bundle,"started":started}
                from .planner import plan
                from .yield_seat import ElasticYield
                try:
                    tasks=plan(root,identity=who,shelves=[shelf],levels=[lv],register=True)["tasks"]
                    if len(tasks)!=6 or any(t["edition"]!=edition or [t["identity"],t["shelf"],t["level"]]!=case[:3] for t in tasks):
                        raise ValueError(("outside registered current six-axis roster",case))
                    result=entry("replay","_run_taskset","_run_taskset",root,tasks,borrowed_flow=code)
                    with closing(connection(root/"damage.sqlite3")) as db:proofs=signed(db,who,shelf,lv)
                    if not proofs:raise ValueError(("lent cohort did not sign the six real lanes",case,result))
                    receipt.update(result=result,proofs=proofs,seconds=time.time()-started)
                    atomic(folder/"complete"/(key+".json"),json.dumps(receipt,ensure_ascii=False).encode())
                except ElasticYield:return
                except Exception as exc:
                    import traceback
                    receipt.update(error=repr(exc),traceback=traceback.format_exc(),seconds=time.time()-started)
                    atomic(folder/"errors"/(key+"-"+bundle+".json"),json.dumps(receipt,ensure_ascii=False).encode())
                found=True;break
        if not found:return


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("slot",type=int);a=p.parse_args()
    work(a.root.resolve(),a.slot)
