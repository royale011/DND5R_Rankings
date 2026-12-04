"""Finish source-recorded gaps after the original three disjoint FLOW queues drain.

No predecessor scheduler, host fallback or non-rostered compute can start here.
"""
from collections import Counter
from contextlib import closing
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from .assignment import policy,slot_for
from .handoff import atomic
from .seal import scope_cells,check_named
from .store import ROOT,connection,digest

UNITS={"primary":("dnd5r-strength-damage-20261202",8),"secondary":("dnd5r-strength-damage-even7-20261203",7),
       "elastic":("dnd5r-strength-damage-elastic1-20261203",1)}

def active(name):
    ans=subprocess.run(["systemctl","--user","show",name,"-p","ActiveState","--value"],capture_output=True,text=True)
    return ans.returncode==0 and ans.stdout.strip() in ("active","activating","deactivating","reloading")

def pool(cls,level):
    return "primary" if level%2 else "elastic" if int(digest((cls,level))[:16],16)%8==0 else "secondary"

def coverage(root,*,include_loans=False):
    ed=policy()["edition"];missing=Counter()
    contract=root/"damage-flow-dispatch.json"
    exceptions=set(map(tuple,json.loads(contract.read_bytes())["primary_inflight"])) if contract.is_file() else set()
    with closing(connection(root/"damage.sqlite3")) as db:
        expected,_=scope_cells(root,db);done={r[0] for r in db.execute("SELECT cell FROM current_cell WHERE edition=?",(ed,))}
        for code in expected.keys()-done:
            _,who,shelf,lv,lane,cls,method=expected[code]
            missing["PC" if slot_for(who,cls,lv,shelf) is not None else "primary" if (cls,lv) in exceptions else pool(cls,lv)]+=1
        if include_loans:
            from .flow_lending import available
            classes={v[1]:v[5] for v in expected.values()};hot=set();hot_cases=set()
            for log in (root/"damage-work").glob("queue-*/dispatch-*.json"):
                if not (Path("/proc")/log.stem.split("-")[-1]).exists():continue
                for who,level,_ in json.loads(log.read_bytes()).get("active",()):
                    hot.add((classes.get(who,who),level));hot_cases.add((who,level))
            return len(expected),missing,available(expected,done,hot_cases,hot)
    return len(expected),missing

def launch(root,label,jobs,kind):
    name,slots=UNITS[label]
    if kind=="receipts":slots=min(slots,jobs,6)
    command=["systemd-run","--user","--collect","--unit="+name,"--working-directory="+str(ROOT),
              "--property=Nice=6","--setenv=DND5R_VECTOR_FLOW_LANE="+label,sys.executable,"strength/flow_cpu.py","--tag","dpr",str(slots),"--",sys.executable,"-Bu","-m"]
    command+=["strength.damage","queue","--output",str(root),"--workers",str(slots),"--group-size","1" if label=="elastic" else "3"] if kind=="physics" else [
              "strength.damage.postflight","--output",str(root),"--priority",str(slots)]
    subprocess.run(["systemctl","--user","reset-failed",name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    subprocess.run(command,check=True,capture_output=True)

def eligible_tasks(root,label):
    todo=[]
    for f in (root/"damage-work/priority/pending").glob("*.json"):
        try:req=json.loads(f.read_text())
        except FileNotFoundError:continue
        from .menu_leases import ready_request
        if not ready_request(root,req):continue
        if req.get("flow_pool",label)==label:todo.append(f)
    return todo

def return_interrupted(root,live):
    priority=root/"damage-work/priority";returned=[]
    for job in (priority/"claimed").glob("*.json"):
        lease=job.with_suffix(".lease")
        if lease.exists():
            try:
                evidence=json.loads(lease.read_text());p=Path(f"/proc/{evidence['pid']}/stat")
                if p.exists() and p.read_text().rsplit(")",1)[1].split()[19]==evidence["boot_ticks"]:continue
            except (FileNotFoundError,ValueError):continue
        elif any(live.values()) or time.time()-job.stat().st_mtime<120:continue
        if not any((priority/s/job.name).exists() for s in ("pending","complete","failed")):
            os.replace(job,priority/"pending"/job.name);returned.append(job.name)
        lease.unlink(missing_ok=True)
    inbox=root/"damage-work/pc-incoming"
    for f in (inbox/"read").glob("*/*.json.gz"):
        proc=f.parent.name
        if not proc.isdigit() or (Path("/proc")/proc).exists() or (inbox/"failed"/(f.name+".json")).exists():continue
        if not (inbox/f.name).exists() and not (inbox/"archive"/f.name).exists():
            os.replace(f,inbox/f.name);returned.append(f.name)
    return returned

def drain_priority(root):
    from .priority import consume
    label=os.environ.get("DND5R_VECTOR_FLOW_LANE","primary")
    while eligible_tasks(root,label):consume(root)

def final_audit(root):
    from .graph_audit import audit
    from .seal import check,activate,sources_ready
    from .banner_summary import summarize
    from .named_defender import official_comparison
    from .peer_dice import report as peer_report
    from .spellslinger_books import report as book_report
    from .cross_host import confirmations
    from .geometry_audit import inventory,record_previous_equal,reissue_pre_fix_observations,import_pc,finish
    from .pause_takeover import manifest as paused_host_manifest
    cut,_=paused_host_manifest(root)
    if cut:
        imported=root/'damage-pc-classes-sources.json'
        if not imported.is_file() or json.loads(imported.read_bytes()).get('cut')!=cut['cut']:
            data={'complete':False,'awaiting_frozen_physical_source_files':True,'cutover':cut['sha256']}
            atomic(root/'damage-work/final-audit.json',json.dumps(data,indent=2).encode())
            return data
    from .resumed_evidence import covers
    if not covers(root):
        data={'complete':False,'awaiting_resumed_windows_source_shards':True}
        atomic(root/'damage-work/final-audit.json',json.dumps(data,indent=2).encode())
        return data
    record_previous_equal(root);reissue_pre_fix_observations(root);import_pc(root);geometry=inventory(root,enqueue=True)
    with closing(connection(root/"damage.sqlite3")) as db:
        expected,_=scope_cells(root,db);graphs=audit(root,db,policy()["edition"],expected,queue_missing=True)
    named=check_named(root);data={"graph_coverage":graphs,"funding_coverage":geometry,"named":named,"complete":False}
    data['supplemental_compute_assignment']=confirmations(root,write=True)
    if graphs["complete"] and not sources_ready(root) and not geometry["unverified_current"] and (root/"damage-peer-physics-pc.sqlite3").is_file() and data['supplemental_compute_assignment']['complete']:
        finish(root,geometry)
        ready=root/"damage-class-ready.json"
        if named["complete"] or not ready.is_file():
            from .profile_census import FILE,combine
            if not (root/FILE).is_file() or not (root/'damage-profile-census.json').is_file():
                # Normally the PC has already shipped this cheap source-funded
                # roster. A stand-alone FLOW release can also reconstruct it.
                for level in range(1,21):
                    subprocess.run([sys.executable,'-B','-m','strength.damage.profile_census','level',str(root),str(level)],check=True)
                combine(root)
            data["banners"]=summarize(root)
            from .locked_receipts import final as closed_writer_cases
            recovered=closed_writer_cases(root)
            data['sqlite_writer_recoveries']={k:v for k,v in recovered.items() if k!='cases'}
            data['spellslinger_book_careers_checked']=book_report(root)['complete']
            smith=official_comparison(root);data["battle_smith"]={k:v for k,v in smith.items() if k not in ("levels","tiers")}
            data["cross_class_raw_dice"]={k:v['production_exact_raw_hits'] for k,v in peer_report(root).items()}
            approved=check(root,deep=True,write_changes=True)
            if approved["complete"]:activate(root,approved);data["complete"]=True
        data["independently_verified_classes"]=ready.is_file()
    atomic(root/"damage-work/final-audit.json",json.dumps(data,ensure_ascii=False,indent=2).encode())
    return data

def main():
    from concurrent.futures import ProcessPoolExecutor
    p=argparse.ArgumentParser();p.add_argument("--output",type=Path,required=True);p.add_argument("--priority",type=int);p.add_argument("--audit",action="store_true")
    a=p.parse_args();root=a.output.resolve();work=root/"damage-work";state=work/"postflight.json";pause=work/"postflight.pause"
    if a.priority:
        with ProcessPoolExecutor(max_workers=a.priority) as pool:
            list(pool.map(drain_priority,[root]*a.priority))
        return
    if a.audit:
        if os.name=="posix" and not os.environ.get("DND5R_FLOW_PHYSICAL_CPUS"):raise ValueError("final verification requires one real FLOW core")
        final_audit(root);return
    if os.name!="posix":raise ValueError("FLOW postflight must run on its existing Linux coordinator")
    from .lease_priority import waiting
    from .source_snapshot import entry
    from .flow_lending import configure
    rounds=0;next_snapshot=0.;attempts={}
    if not state.exists():atomic(state,json.dumps({"at":time.time(),"state":"waiting for the existing signed FLOW cohorts"}).encode())
    while not pause.exists() and not list(work.glob("queue-*/pause.request")):
        if (work/"menu-transition").is_dir():entry("menu_transition","recover_changed","recover_changed",root)
        live={tag:active(name) for tag,(name,_) in UNITS.items()}
        # The ordinary controllers and short functional loans retain priority.
        if all(live.values()) or (live["primary"] and live["secondary"] and waiting()):
            configure(root,0)
            time.sleep(50);continue
        if time.monotonic()<next_snapshot:
            time.sleep(min(50,max(1,next_snapshot-time.monotonic())));continue
        for _ in range(8):
            from .handoff import drain
            if not drain(root,32):break
        recovered=return_interrupted(root,live)
        fixed=entry("resume","recover","recover",root)
        workbox=entry("maintenance","submit","submit",root)
        total,missing,loan_cases=coverage(root,include_loans=True)
        # After a pool has exhausted its original list, a few remaining lanes
        # should not reserve e.g. seven real CPUs for one person. Its existing
        # single-core borrowers can also complete those original cases.
        short_tails={tag for tag,is_live in live.items() if not is_live and
                     0<missing[tag]<6*UNITS[tag][1] and not eligible_tasks(root,tag)}
        available=sum(UNITS[tag][1] for tag,is_live in live.items() if not is_live and
                      (not missing[tag] or tag in short_tails) and not eligible_tasks(root,tag))
        if waiting():available=max(0,available-1)
        shared=configure(root,available,loan_cases)
        data={"at":time.time(),"active":live,"remaining_owned":dict(missing),"expected":total,"source_repair":workbox,
              "unresolved":fixed["unresolved"],"returned_after_interrupted_transactions":recovered,"iteration":rounds,
              "released_slots_available":available,"signed_worklist_candidates":len(loan_cases),"new_single_slot_units":shared}
        atomic(state,json.dumps(data,ensure_ascii=False,indent=2).encode());rounds+=1
        for tag,status in live.items():
            if status:continue
            if tag=="elastic" and waiting():continue
            if tag in short_tails:continue
            tasks=len(eligible_tasks(root,tag))
            # A released owning pool can resume its remaining numerical cases;
            # each fixed result is rechecked individually before any dice call.
            if missing[tag]:
                # A deterministic defect must not be retried at full load forever.
                # Fresh signed rows, corrected source code or a new targeted
                # recovery ticket immediately invalidate this wait condition.
                mark=(missing[tag],tuple(fixed["unresolved"]),sum(len(v) for v in (fixed["restored_priority"],fixed["new_dispatch_retries"])),
                      max(f.stat().st_mtime_ns for f in Path(__file__).parent.glob("*.py")))
                prev,n=attempts.get(tag,(None,0));n=n+1 if prev==mark else 1;attempts[tag]=(mark,n)
                if n<=2:launch(root,tag,missing[tag],"physics")
                elif tasks:launch(root,tag,tasks,"receipts")
            elif tasks:launch(root,tag,tasks,"receipts")
        if not missing and not any(live.values()) and not any(eligible_tasks(root,k) for k in live):
            subprocess.run([sys.executable,"strength/flow_cpu.py","--tag","dpr-final-verify","1","--",sys.executable,
                "-Bu","-m","strength.damage.postflight","--output",str(root),"--audit"],check=True)
            data["final_audit"]=json.loads((work/"final-audit.json").read_text())
            atomic(state,json.dumps(data,ensure_ascii=False,indent=2).encode())
            if data["final_audit"]["complete"]:return
        next_snapshot=time.monotonic()+(60 if available and loan_cases else 120)
if __name__=="__main__":main()
