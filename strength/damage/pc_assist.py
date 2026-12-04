"""One transferable PC-owned cohort per short loan of physical core 14."""
import argparse
from collections import defaultdict
from contextlib import closing
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from .assignment import SLOTS,policy,slot_for
from .handoff import atomic,export
from .pc_claims import Claims
from .planner import plan
from .replay import replay
from .store import ROOT,connection

def one(source,work,cpu):
    if (Path(work)/f'assist{cpu}.pause').is_file():return 0
    from .source_snapshot import pin
    source_bundle=pin()
    from .planner import plan
    from .replay import replay
    from .pc_claims import Claims
    if os.name!="nt" or os.environ.get("DND5R_VECTOR_CPU_MASK")!=hex(1<<cpu):raise RuntimeError(("a different physical core was offered",cpu))
    import ctypes
    from ctypes import wintypes
    k=ctypes.windll.kernel32;k.GetCurrentProcess.restype=wintypes.HANDLE
    k.SetPriorityClass.argtypes=(wintypes.HANDLE,wintypes.DWORD);k.SetPriorityClass(k.GetCurrentProcess(),0x4000)
    proposal=plan(source,register=False);ed=proposal["edition"];batch=defaultdict(list)
    with closing(connection(source/"damage.sqlite3")) as db:
        people=list(db.execute("SELECT * FROM identity"))
        classes={(r["identity"],r["shelf"]):r["base"] for r in people};source_family={(r["identity"],r["shelf"]):r["method"] for r in people}
    for task in proposal["tasks"]:
        who,s,lv=task["identity"],task["shelf"],task["level"];cl=classes[who,s];seat=slot_for(who,cl,lv,s)
        if seat is not None:batch[seat,who,s,lv].append(task)
    # Finished reference chassis and the remaining heavy classes are both
    # eligible; a case may be taken only after its parent consumer has enrolled.
    accepted=0;claims=Claims(work,cpu,ed)
    try:
        from .tail_costs import PREFER,NEXT_CLASS,record as record_tail_cost
        if cpu==14:
            from .peer_dice import pending,benchmark
            controls=pending()
            if controls:benchmark(controls[0]);return 1
        activity=work/f"assist{cpu}-choice.json"
        previous=json.loads(activity.read_bytes()).get("work") if activity.is_file() else ""
        from .pc_geometry import one as recheck_geometry
        if previous=="ordinary" and recheck_geometry(source,work,claims):
            atomic(activity,b'{"work":"geometry"}');return 1
        from .named_worker import one as manuscript
        if cpu==14 and previous=="ordinary" and (work/"tail-costs"/"qualified-Sorcerer.json").is_file() and manuscript(source,work,slot=cpu):
            atomic(activity,b'{"work":"manuscript"}');return 1
        from .yield_seat import PCLoanCheckpoint
        os.environ.update(DND5R_PC_LOAN_SLOT=str(cpu),DND5R_PC_LOAN_FOLDER=str(work),
                          DND5R_PC_LOAN_DEADLINE=str(time.monotonic()+(120 if cpu in (10,12) else 180)))
        from .source_revision import needed
        priority={}
        for ticket in (work/"source-priority").glob("*.json"):
            request=json.loads(ticket.read_bytes());who,shelf,level=request["case"]
            if request.get("loan")!=cpu or needed(who,level)!=request.get("rule"):continue
            if claims.completed((who,shelf,level)):
                closed=ticket.parent/"signed"/ticket.name;closed.parent.mkdir(exist_ok=True)
                os.replace(ticket,closed);continue
            priority[who,shelf,level]=ticket
        want=next((style for style in ("official","branch-pair") if not (work/"tail-costs"/("qualified-"+PREFER[cpu]+"-"+style+".json")).is_file()),None)
        class_order={cls:at for at,cls in enumerate(NEXT_CLASS[cpu])}
        for (slot,who,s,lv),tasks in sorted(batch.items(),key=lambda t:
              (t[0][1:] not in priority,class_order.get(classes[t[0][1],t[0][2]],3) if t[0][3]==20 else 4,
               want is not None and source_family[t[0][1],t[0][2]]!=want,"/" in t[0][1],-t[0][3],t[0][1],t[0][2])):
            case=(who,s,lv)
            if not claims.take(case,slot):continue
            atomic(activity,b'{"work":"ordinary"}')
            dest=work/SLOTS[slot][0]
            try:
                atomic(work/f"assist{cpu}.json",json.dumps({"state":"working","identity":who,"shelf":s,"level":lv,"pid":os.getpid(),"source_bundle":source_bundle,"at":time.time()}).encode())
                from .menu_leases import other_work_first
                with other_work_first():outcome=replay(source,tasks=tasks,variant_dir=dest)
                path=export(dest,who,s,lv,ed);claims.finish(case,"partial: shared physical menu still owned" if outcome.get("deferred_shared_lanes") else "signed")
                record_tail_cost(work,who,s,lv)
                atomic(work/f"assist{cpu}.json",json.dumps({"state":"partially signed" if outcome.get("deferred_shared_lanes") else "signed","identity":who,"shelf":s,"level":lv,
                       "result":outcome,"receipt":path.name if path else None,"pid":os.getpid(),"at":time.time()},ensure_ascii=False).encode())
                accepted+=1
            except PCLoanCheckpoint:
                claims.finish(case,"partial: committed fixed choices")
                atomic(work/f"assist{cpu}.json",json.dumps({"state":"fixed checkpoints signed","identity":who,"shelf":s,"level":lv,
                       "pid":os.getpid(),"source_bundle":source_bundle,"at":time.time()},ensure_ascii=False).encode())
                accepted+=1
            except BaseException:
                claims.finish(case,"failed");raise
            break
        if not accepted and manuscript(source,work,slot=cpu):accepted+=1
    finally:claims.close()
    return accepted

def main():
    p=argparse.ArgumentParser();p.add_argument("--one",action="store_true");p.add_argument("--cpu",type=int,choices=(10,12,14),default=14)
    p.add_argument("--source",type=Path,required=True);p.add_argument("--work",type=Path,required=True);a=p.parse_args()
    if a.one:
        from .source_snapshot import entry
        return 0 if entry("pc_assist","one","one",a.source.resolve(),a.work.resolve(),a.cpu) else 3
    from .menu_leases import try_lease
    from .store import digest
    guard=try_lease(a.work/'assist-supervisors',digest(('one supervisor per PC loan',a.cpu)))
    if guard is None:return 0
    with closing(guard):return serve(a)


def serve(a):
    from .pc_claims import process
    atomic(a.work/f'assist{a.cpu}-supervisor.json',json.dumps({'pid':os.getpid(),'birth':process(os.getpid()),'at':time.time()}).encode())
    control=a.work/f"assist{a.cpu}.pause";ctl=ROOT/"tmp/strength-vectors/execution-policy.json"
    while not control.exists() and json.loads(ctl.read_text("utf8")).get("new_local_cpu_workers"):
        if a.cpu==14 and 13<=time.localtime().tm_min<=16:
            time.sleep(12);continue
        tag="orchestration" if a.cpu==14 else f"dpr-loan{a.cpu}"
        proc=subprocess.run([sys.executable,"-m","strength.windows_cpu","--tag",tag,"--slots","1","--wait","35","--",
                  sys.executable,"-B","-u","-m","strength.damage.pc_assist","--one","--cpu",str(a.cpu),"--source",str(a.source),"--work",str(a.work)],
                  capture_output=True,text=True,encoding='utf8',errors='replace')
        if proc.returncode and 'TimeoutError: requested physical seats occupied' in proc.stderr and '"host": "NERO-PC"' not in proc.stderr:
            # An independent proof or another authorized producer still owns
            # the loan. No numerical work started, so retain the lender loop.
            atomic(a.work/f'assist{a.cpu}-lease-wait.json',json.dumps({'cpu':a.cpu,'at':time.time(),'reason':'the shared physical seat is in use'}).encode());continue
        if proc.returncode==3:
            states=[json.loads(x.read_text("utf8")) for x in a.work.glob("*/dispatch.json")]
            if len(states)==4 and all(v.get("finished") for v in states):return
            time.sleep(30);continue
        if proc.returncode:
            detail={'cpu':a.cpu,'returncode':proc.returncode,'error':(proc.stderr or proc.stdout)[-3200:],'at':time.time()}
            atomic(a.work/f'assist{a.cpu}-failure.json',json.dumps(detail,ensure_ascii=False).encode());raise RuntimeError(("inspect PC helper, its completed transactions are saved",proc.returncode,detail['error']))
    return 0
if __name__=="__main__":raise SystemExit(main())
