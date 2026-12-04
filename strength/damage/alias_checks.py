"""Verify the finite reaction-stock alias on real, still-uncached high-tier caster calls."""
from pathlib import Path
from types import SimpleNamespace
from contextlib import closing
import hashlib
import json
import os
import sqlite3
import time
from .store import ROOT,digest,legacy_imports

def possible(cls,lv):
    return lv>=17 and cls in ("Bard","Wizard","Sorcerer","Psion","Warlock","Cleric","Druid")

def approved_current(physics):
    from official_damage_barbs_alias import approved,normalize
    import inspect
    prior=approved(physics)
    paths=(Path(__file__).with_name("reaction-stock-controls.json"),ROOT/"tmp/strength-vectors/stage/damage-flow-alias-controls.json")
    for path in paths:
        if not path.is_file():continue
        doc=json.loads(path.read_text("utf8"));kernel=doc.get("kernels",{}).get(physics,{})
        if not prior:
            cert=doc.get("certified_transform",{});old=cert.get("programs",{}).get(physics,[]);routes=cert.get("original_routes",[])
            if cert.get("normalization_sha256")!=hashlib.sha256(inspect.getsource(normalize).encode()).hexdigest():continue
            if {r["samples"] for r in old if r["cases"]>=160 and r["raw_sha256"]==r["normalized_sha256"]}!={256,8192}:continue
            if {r["prepared"] for r in routes if {256,8192}<=set(r["samples"]) and len(r["funded_card"])==64}!={True,False}:continue
        if not kernel.get("admitted"):continue
        cases=kernel.get("cases",())
        if {r["samples"] for r in cases}>={256,2048,8192} and all(len(r["ordered_result_sha256"])==64 for r in cases):
            return True
    return False

def capture(root,work,physics,n,seed,context):
    if not work or not context:return
    request=ROOT/"tmp/strength-vectors/stage/damage-work/alias-probe.request"
    if not request.is_file():return
    folder=request.parent/"alias-probes";folder.mkdir(exist_ok=True)
    charge="-paid" if context.get("prepared") else ""
    name=folder/f"{physics[:12]}-{n}{charge}.json"
    if name.is_file():return
    portion=work[:300]
    if sum(any(e.get("scc") or e.get("sccBurn") for turn in job["turns"] for e in turn) for _,job in portion)<8:return
    doc={"physics":physics,"seed":seed,"trials":n,"menu":context,"misses_in_original_call":len(work),"prefix_jobs":[j for _,j in portion]}
    text=json.dumps(doc,ensure_ascii=False,separators=(",",":")).encode()
    part=name.with_suffix("."+str(os.getpid())+".part");part.write_bytes(text)
    made=False
    try:
        # Atomic create-only publication across workers. Only read the finished file.
        os.link(part,name);made=True
    except FileExistsError:pass
    finally:part.unlink(missing_ok=True)
    if made:
        queue=request.parent/"priority/pending";queue.mkdir(parents=True,exist_ok=True)
        key=queue/("001-reaction-"+physics[:12]+"-"+str(n)+charge+".json");tmp=key.with_suffix(".new")
        tmp.write_text(json.dumps({"operation":"finite-reaction-alias"}),"utf8");os.replace(tmp,key)

def check(folder):
    import fcntl
    root=Path(folder);lock=root/"damage-work/alias-probes/check.lock";lock.parent.mkdir(parents=True,exist_ok=True)
    with lock.open("a") as fd:
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return {"state":"another existing leased cohort is already checking these captured inputs"}
        old=root/"damage-flow-alias-controls.json";files={f.name for f in lock.parent.glob("*.json")}
        if old.is_file():
            data=json.loads(old.read_text("utf8"))
            covered={r["path"] for kernel in data["kernels"].values() for r in kernel["cases"]}
            if covered==files:return data
        return _check(root)

def _check(folder):
    legacy_imports()
    from official_damage_barbs_alias import SameDice,approved
    from official_damage_barbs_kernel import Stream
    from .portable import selected_flow,program
    from .flow_save_checks import node_cpu_seconds
    root=Path(folder);examples=root/"damage-work/alias-probes";results={}
    for kind in ("official","expanded"):
        _,physics,_=program(kind)
        if not approved(physics):raise ValueError(("prior equivariance, physical kernel and paid/unpaid cards are not certified",physics))
        rows=[]
        for f in sorted(examples.glob(physics[:12]+"-*.json")):
            x=json.loads(f.read_bytes());jobs=x["prefix_jobs"];n=x["trials"];seed=x["seed"]
            if x["physics"]!=physics or not possible(x["menu"]["class"],x["menu"]["level"]):raise ValueError(("wrong high-tier capture",f))
            with closing(Stream(selected_flow(kind))) as sampler,closing(sqlite3.connect(":memory:")) as db:
                db.execute("CREATE TABLE dice(h BLOB PRIMARY KEY,v TEXT NOT NULL) WITHOUT ROWID")
                original=sampler(jobs,n,seed);counts=[];spent=[]
                def send(js,budget,case_seed):
                    t=node_cpu_seconds(sampler);out=sampler(js,budget,case_seed)
                    counts.append(len(js));spent.append(node_cpu_seconds(sampler)-t);return out
                store=SimpleNamespace(values={},db=db,priors=[db])
                alias=SameDice(store,send);new=alias(jobs,n,seed)
                original_digest=digest(original)
                if new!=original or digest(new)!=original_digest:raise ValueError(("alias changed a real raw result",f))
                first=sum(counts);before=list(alias.counts)
                store.values.clear();counts.clear();hot=alias(jobs,n,seed)
                if hot!=original or digest(hot)!=original_digest:raise ValueError(("replaying cached aliases changed an actual ordered batch",f))
                raw_valid=sum('scc' in e or 'sccBurn' in e for job in jobs for turn in job['turns'] for e in turn)
                rows.append({"path":f.name,"fixture_sha256":hashlib.sha256(f.read_bytes()).hexdigest(),"context":x["menu"],"samples":n,
                    "seed":seed,"raw_misses":len(jobs),"raw_call":x["misses_in_original_call"],"eligible_events":raw_valid,
                    "unique_canonical_inputs":before[2],"canonical_dice":before[3],"total_cold_dice":first,
                    "total_dice_after_loading_confirmed_canonical_keys":sum(counts),"ordered_result_sha256":original_digest})
        if rows:
            raw=sum(r["raw_misses"] for r in rows);cold=sum(r["total_cold_dice"] for r in rows);warm=sum(r["total_dice_after_loading_confirmed_canonical_keys"] for r in rows)
            results[physics]={"cases":rows,"raw":raw,"cold":cold,"warm":warm,"admitted":cold<raw}
    out={"schema":1,"kernels":results};dest=root/"damage-flow-alias-controls.json";tmp=dest.with_suffix(".checking");tmp.write_text(json.dumps(out,indent=2,ensure_ascii=False),"utf8");os.replace(tmp,dest)
    return out
