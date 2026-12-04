"""One physical PC seat, consuming the same signed cells as the FLOW planner."""
from __future__ import annotations
import argparse
import json
import os
import time
from pathlib import Path
from .assignment import SLOTS,install,slot_for
from .store import connection
from .planner import plan
from .replay import replay

def write(path,doc):
    from .handoff import atomic
    atomic(path,json.dumps(doc,ensure_ascii=False,indent=2).encode())

def main():
    from .source_snapshot import pin
    source_bundle=pin()
    from .planner import plan
    from .replay import replay
    p=argparse.ArgumentParser();p.add_argument("--source",type=Path,required=True);p.add_argument("--work",type=Path,required=True)
    p.add_argument("--slot",type=int,required=True);args=p.parse_args();base=args.source.resolve()
    if os.name!="nt" or args.slot not in range(4):raise ValueError("requires one allocated PC seat")
    if not os.environ.get("DND5R_VECTOR_CPU_MASK"):raise ValueError("start within strength.windows_cpu")
    os.environ.pop("DND5R_STRENGTH_REMOTE_DICE",None)
    key=SLOTS[args.slot][0];out=args.work.resolve()/key;out.mkdir(parents=True,exist_ok=True)
    status=out/"dispatch.json";stamp=install(base)
    db=connection(base/"damage.sqlite3");classes={(r["identity"],r["shelf"]):r["base"] for r in db.execute("SELECT * FROM identity")};db.close()
    proposal=plan(base,register=False);cells=proposal["tasks"]
    from .pc_claims import Claims
    claims=Claims(args.work,args.slot,proposal["edition"])
    if args.slot in (0,3):
        from .named_worker import register
        register(args.work,args.slot)
    wants={};assigned={}
    for t in cells:
        owner=slot_for(t["identity"],classes[t["identity"],t["shelf"]],t["level"],t["shelf"])
        if owner is not None:
            k=(t["identity"],t["shelf"],t["level"]);wants.setdefault(k,[]).append(t);assigned[k]=owner
    order=sorted(wants,key=lambda q:(assigned[q]!=args.slot,0 if q[0].endswith(" [已付款本职]") and q[2]<=3 else
              1 if q[2]==20 and q[0] in ("base:Warlord/KT-CLL","Wizard","Sorcerer","Paladin") else
              2 if q[0].endswith(" [已付款本职]") else 3, q[2] if assigned[q]==args.slot else -q[2],q[0],q[1]))
    prior_cells=prior_fixed=0
    if (out/"damage.sqlite3").is_file():
        old=connection(out/"damage.sqlite3")
        try:
            if old.execute("SELECT 1 FROM sqlite_master WHERE name='current_cell'").fetchone():
                prior_cells=old.execute("SELECT COUNT(*) FROM current_cell WHERE edition=?",(proposal["edition"],)).fetchone()[0]
                prior_fixed=old.execute("SELECT COUNT(*) FROM current_fixed WHERE edition=?",(proposal["edition"],)).fetchone()[0]
        finally:old.close()
    completed=0;reuse=0;new=0;failed=[];issued=0;phys=0
    state={"host":"NERO-PC","pid":os.getpid(),"slot":args.slot,"assignment":stamp}
    try:
        for ordinal,(who,shelf,lv) in enumerate(order):
            current_bundle=pin()
            if source_bundle!=current_bundle:
                claims.close()
                from .pc_claims import Claims
                from .replay import replay
                claims=Claims(args.work,args.slot,proposal["edition"]);source_bundle=current_bundle
            k=(who,shelf,lv);owner=assigned[k]
            if not claims.take(k,owner):continue
            if args.slot in (0,3) and ordinal%3==0 and claims.enrolled(3):
                from .named_worker import one
                one(base,args.work,slot=args.slot)
            tasks=wants[who,shelf,lv]
            state={"host":"NERO-PC","pid":os.getpid(),"physical_mask":os.environ.get("DND5R_VECTOR_CPU_MASK"),"assignment":stamp,"source_bundle":source_bundle,
                   "slot":args.slot,"home_slot":owner,"identity":who,"shelf":shelf,"level":lv,"task_ids":[r["key"] for r in tasks],
                   "complete_now":completed,"archived_at_start":prior_cells,"fixed_at_start":prior_fixed,"complete_all":prior_cells+completed,"reused_fixed":reuse,"new_fixed":new,"new_physical_jobs":issued,"reused_physical":phys,
                   "failed":failed,"time":time.time()}
            write(status,state);print("lease",who,lv,shelf,flush=True)
            try:
                receipt_dir=args.work.resolve()/SLOTS[owner][0]
                from .source_snapshot import entry
                from .menu_leases import other_work_first
                with other_work_first():result=entry("replay","replay","replay",base,tasks=tasks,variant_dir=receipt_dir,local_only=False)
                completed+=result.get("signed_cells",0);new+=result.get("native_replays",0);reuse+=result.get("proven_identical_menus",0)
                issued+=result.get("new_physical_jobs",0);phys+=result.get("cold_or_warm_dice_reused",0)
                try:
                    from .handoff import export
                    export(receipt_dir,who,shelf,lv,proposal["edition"])
                except ImportError:
                    pass
                claims.finish(k,"partial: shared physical menu still owned" if result.get("deferred_shared_lanes") else "signed")
                from .tail_costs import record as record_tail_cost
                record_tail_cost(args.work,who,shelf,lv)
            except Exception as exc:
                import traceback
                failed.append({"identity":who,"shelf":shelf,"level":lv,"error":repr(exc),"traceback":traceback.format_exc()})
                claims.finish(k,"failed")
        if args.slot in (0,3) and claims.enrolled(3):
            from .named_worker import one
            while one(base,args.work,slot=args.slot):pass
    finally:
        claims.close()
        write(status,{**state,"complete_now":completed,"archived_at_start":prior_cells,"fixed_at_start":prior_fixed,"complete_all":prior_cells+completed,"reused_fixed":reuse,"new_fixed":new,"new_physical_jobs":issued,"reused_physical":phys,
                      "failed":failed,"finished":not failed,"time":time.time()})
if __name__=="__main__":main()
