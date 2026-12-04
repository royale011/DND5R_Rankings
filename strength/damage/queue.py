"""New vector scheduler. Jobs checkpoint one fixed choice at a time and never invoke a predecessor queue."""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import sys
import time
import traceback
from collections import defaultdict
from contextlib import closing
from datetime import datetime,timezone
from pathlib import Path
from .store import connection,create,digest
from .planner import plan


def atomic(path,data):
    part=path.with_suffix(path.suffix+"."+str(os.getpid())+".new")
    part.write_text(json.dumps(data,ensure_ascii=False,indent=2),"utf8");os.replace(part,path)


def cohort(job):
    from .source_snapshot import entry
    return entry("queue","pinned_cohort","cohort",job)

def pinned_cohort(job):
    from .source_snapshot import pin
    source_bundle=pin()
    from .replay import run_taskset
    from .priority import consume
    from .yield_seat import due,ElasticYield
    out,change,pack,state_dir,local_only=job
    failed=[];done=[];counts=defaultdict(int)
    try:consume(out)
    except ElasticYield:return {"counts":{},"done_keys":[],"failed":[],"yielded":True}
    groups=defaultdict(list)
    for row in pack:groups[row["identity"],row["shelf"]].append(row)
    for (who,shelf),tasks in groups.items():
        if due(out):break
        try:
            from .menu_leases import other_work_first
            from contextlib import nullcontext
            with (other_work_first() if not (change.get("resources") or change.get("scenes")) else nullcontext()):
                statistics=run_taskset(out,tasks,change,local_only=local_only)
            if not (change.get("resources") or change.get("scenes")):
                from .base_ready import emit
                emit(out,who)
            for k,v in statistics.items():counts[k]+=v
            if not any(statistics.get(k) for k in ("delegated_to_other_host","archived_scope_skipped","held_by_other_current_worker")):
                if statistics.get("deferred_shared_lanes"):
                    with closing(connection(Path(out)/"damage.sqlite3")) as actual:
                        done.extend(t["key"] for t in tasks if actual.execute("SELECT 1 FROM task WHERE id=? AND status='done'",(t["key"],)).fetchone())
                else:done.extend(t["key"] for t in tasks)
        except ElasticYield:
            counts["yielded_after_committed_fixed"]+=1;break
        except Exception as exc:
            failed.append(dict(identity=who,shelf=shelf,level=tasks[0]["level"],lanes=[t["lane"] for t in tasks],
                               error=repr(exc),traceback=traceback.format_exc()))
        stat={"cohort":pack[0]["level"],"last":who,"counts":dict(counts),"done_keys":done,"failed":failed,"source_bundle":source_bundle,
              "time":datetime.now(timezone.utc).isoformat()}
        atomic(Path(state_dir)/("worker-"+str(os.getpid())+".json"),stat)
    return {"cohort":pack[0]["level"],"counts":dict(counts),"done_keys":done,"failed":failed,"source_bundle":source_bundle}


def run(output,*,workers=4,classes=(),levels=(),families=(),local_only=False,task_file=None,group_size=4,min_free_gib=18):
    from .replay import result_tables
    out=Path(output).resolve();db=create(out);result_tables(db)
    if task_file:
        change=json.loads(Path(task_file).read_text("utf8"))
    else:change={"resources":[],"scenes":[]}
    model=plan(out,change,levels=list(levels) or None,register=True)
    if model["unresolved"]:raise ValueError(model["unresolved"])
    edition=model["edition"]
    groupinfo={(r["identity"],r["shelf"]):tuple(r[k] for k in ("base","method")) for r in db.execute("SELECT * FROM identity")}
    done={r[0] for r in db.execute("SELECT id FROM task WHERE edition=? AND status='done'",(edition,))}
    by=defaultdict(list)
    for r in model["tasks"]:
        cls,kind=groupinfo[r["identity"],r["shelf"]]
        from .assignment import owner_ok
        from .flow_split import allowed as flow_lane_allowed
        if not owner_ok(out,r["identity"],cls,r["level"],change,r["shelf"]) or (not change["resources"] and not change["scenes"] and not flow_lane_allowed(out,cls,r["level"])):continue
        if r["key"] in done or (classes and cls not in classes) or families and kind not in families:continue
        by[cls,r["level"]].append(r)
    db.close()
    state=out/"damage-work"/("queue-"+edition[:18]);state.mkdir(parents=True,exist_ok=True)
    prompt=state/"pause.request"
    pending=[]
    alternating=(1,17,2,11,3,5,4,18,6,12,7,19,8,13,9,20,10,14,15,16)
    for cls,lv in sorted(by,key=lambda x:(alternating.index(x[1]),x[0])):
        ids=sorted(set((r["identity"],r["shelf"]) for r in by[cls,lv]))
        for i in range(0,len(ids),group_size):
            selected=set(ids[i:i+group_size])
            pending.append((str(out),change,[r for r in by[cls,lv] if (r["identity"],r["shelf"]) in selected],str(state),local_only))
    finished=0;failures=[];progress=state/("dispatch-"+str(os.getpid())+".json")
    def status(active):
        atomic(progress,dict(edition=edition,scope={"classes":classes,"levels":levels,"families":families},
                             remaining=len(pending),active=active,completed=finished,failed=failures,
                             paused=prompt.exists(),time=datetime.now(timezone.utc).isoformat()))
    active={}
    with concurrent.futures.ProcessPoolExecutor(max_workers=workers,max_tasks_per_child=1) as pool:
        while pending or active:
            while pending and len(active)<workers and not prompt.exists():
                if os.name=="nt":
                    from strength.damage.store import legacy_imports
                    legacy_imports()
                    from extension_damage_audit_queue import physical_free
                    if physical_free()<min_free_gib:break
                job=pending.pop(0);future=pool.submit(cohort,job)
                active[future]=(job[2][0]["identity"],job[2][0]["level"],len(job[2]))
            status(list(active.values()))
            if not active:
                if prompt.exists():break
                time.sleep(10);continue
            completed,_=concurrent.futures.wait(active,timeout=45,return_when=concurrent.futures.FIRST_COMPLETED)
            for future in completed:
                label=active.pop(future)
                try:
                    result=future.result();failures.extend(result["failed"]);finished+=len(result["done_keys"])
                    print("vector group",label,result["counts"],"errors",len(result["failed"]),flush=True)
                except Exception as err:
                    failures.append({"group":label,"error":repr(err)})
    status([])
    if failures:raise RuntimeError(("source-specific worker failures",len(failures),progress))
    return finished
