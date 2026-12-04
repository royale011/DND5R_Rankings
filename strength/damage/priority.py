"""One small high-priority cut, executed by an existing FLOW worker within its CPU allocation."""
from __future__ import annotations
import json
import os
import sqlite3
import time
import traceback
from pathlib import Path

def consume(output):
    if os.name!="posix":return
    from .handoff import drain
    drain(output,max_packets=16)
    from .base_ready import settle_pending
    settle_pending(output)
    root=Path(output)/"damage-work/priority"
    pending=root/"pending"
    if not pending.is_dir():return
    def priority(file):
        name=file.name
        return (0 if name.startswith("000-") else 1 if name.startswith(("retry-interface-","retry-zlib-","repair-geometry-")) else 2,name)
    for message in sorted(pending.glob("*.json"),key=priority):
        try:preview=json.loads(message.read_text("utf8"))
        except FileNotFoundError:continue
        if "flow_pool" in preview and preview["flow_pool"]!=os.environ.get("DND5R_VECTOR_FLOW_LANE","primary"):continue
        from .menu_leases import ready_request
        if not ready_request(output,preview):continue
        running=root/"claimed"/message.name
        running.parent.mkdir(parents=True,exist_ok=True)
        try:os.rename(message,running)
        except FileNotFoundError:continue
        lease=running.with_suffix(".lease")
        start=Path(f"/proc/{os.getpid()}/stat").read_text().rsplit(")",1)[1].split()[19]
        lease.write_text(json.dumps({"pid":os.getpid(),"boot_ticks":start,"at":time.time()}),"utf8")
        from .cohort_lock import HeldByCurrentWorker
        from .yield_seat import ElasticYield
        try:
            request=json.loads(running.read_text("utf8"))
            command=request["operation"]
            if command=="named_cards":
                from .named_cards import build_cards
                result=build_cards(output)
            elif command=="acceptance":
                from .acceptance import controls
                result=controls(output)
            elif command=="numerical-scene-and-weights":
                from .acceptance import physical_interventions
                result=physical_interventions(output)
            elif command=="arcana":
                from .source_checks import arcana
                result=arcana(output,request["level"])
            elif command=="au-magen-cost":
                from .source_checks import magen
                result=magen(output)
            elif command=="source-bonus-opportunity":
                from .source_checks import bonus_cases
                result=bonus_cases(output)
            elif command=="source-class-attack":
                from .source_checks import printed_attacks
                result=printed_attacks(output)
            elif command=="source-geometry":
                from .source_checks import weapon_geometry
                result=weapon_geometry(output)
            elif command=="verify-funded-geometry":
                from .geometry_audit import validate
                result=validate(output,request["identity"],request["shelf"],request["level"],request["cases"])
            elif command=="base-reference":
                from .replay import replay
                from .base_ready import emit,promoted
                if request.get("any_flow_seat"):result=promoted(output,request["identity"],request["level"])
                else:result=replay(output,identity=request["identity"],levels=[request["level"]],shelves=["same"])
                emit(output,request["identity"])
            elif command=="reclaim-failed-group":
                from .repair import reclaim
                result=reclaim(output,request)
            elif command=="finish-shared-inputs":
                from .replay import replay
                from .menu_leases import other_work_first
                who,shelf,level=request["source_case"]
                with other_work_first():result=replay(output,identity=who,shelves=[shelf],levels=[level])
                if result.get("held_by_other_current_worker") or result.get("deferred_shared_lanes"):raise HeldByCurrentWorker((who,shelf,level))
                if request.get('stopped_host_cut'):
                    from .pause_takeover import manifest,complete_case
                    cut,_=manifest(output)
                    if cut.get('sha256')!=request['stopped_host_cut']:raise ValueError(('stale frozen checkpoint claim',who,shelf,level))
                    if not complete_case(output,who,shelf,level,cut['edition']):raise HeldByCurrentWorker((who,shelf,level))
                elif request.get('released_sqlite_error'):
                    from .pause_takeover import complete_case
                    from .assignment import policy
                    if not complete_case(output,who,shelf,level,policy()['edition']):raise HeldByCurrentWorker((who,shelf,level))
            elif command=="portable-save-cache":
                from .flow_save_checks import compare
                result=compare(output)
            elif command=="finite-reaction-alias":
                from .alias_checks import check
                result=check(output)
            elif command=="peer-dice-benchmark":
                from .peer_dice import location,benchmark
                filename=request["capture"]
                if Path(filename).name!=filename:raise ValueError("invalid captured numerical case")
                result=benchmark(location()/"captured"/filename)
            elif command=="source-recipes":
                from .recipes import backfill
                result=backfill(output,request["class"],request["levels"])
            elif command=="printed-source-revision":
                from .source_revision import replay_stale
                result=replay_stale(output,request["cases"])
            elif command=="witnesses":
                from .witnesses import build
                result=build(output)
            elif command=="named_physics":
                from .named_engine import run_cases
                result=run_cases(output,request["identities"],request.get("levels"))
            else:raise ValueError(("unknown priority task",command))
            response={"state":"complete","request":request,"result":result,"time":time.time()}
        except ElasticYield:
            os.replace(running,message);lease.unlink(missing_ok=True);raise
        except HeldByCurrentWorker:
            os.replace(running,message);lease.unlink(missing_ok=True);return
        except sqlite3.OperationalError as exc:
            from .graph_write_batch import busy
            if busy(exc):
                attempt=int(request.get('sqlite_attempt',0))+1
                from .handoff import atomic
                atomic(root/'retryable-writer'/running.name,json.dumps({'request':request,'error':repr(exc),'at':time.time()}).encode())
                request.update(sqlite_attempt=attempt,retry_after=time.time()+min(120,5*attempt))
                atomic(message,json.dumps(request,ensure_ascii=False).encode())
                running.unlink();lease.unlink(missing_ok=True);return
            response={"state":"failed","request":request,"error":repr(exc),"traceback":traceback.format_exc(),"time":time.time()}
        except Exception as exc:
            response={"state":"failed","request":request,"error":repr(exc),"traceback":traceback.format_exc(),"time":time.time()}
        result_dir=root/response["state"];result_dir.mkdir(parents=True,exist_ok=True)
        out=result_dir/message.name;part=out.with_suffix(".new");part.write_text(json.dumps(response,ensure_ascii=False,indent=2),"utf8");os.replace(part,out)
        running.unlink();lease.unlink(missing_ok=True);return
