"""Alternate complete real Node batches on the same leased FLOW CPU."""
from contextlib import ExitStack
from pathlib import Path
from statistics import median
import hashlib
import json
import os
import time
from .portable import program,fast_candidate
from .store import ROOT,digest,legacy_imports

def node_cpu_seconds(stream):
    # Child CPU time excludes other characters competing for the same physical
    # pool. Read utime/stime after the closing ')' of the executable name.
    fields=Path(f"/proc/{stream.proc.pid}/stat").read_text().rsplit(")",1)[1].split()
    return (int(fields[11])+int(fields[12]))/os.sysconf("SC_CLK_TCK")

def compare(root):
    legacy_imports()
    from official_damage_barbs_kernel import Stream
    results={}
    for kind in ("official","expanded"):
        original,canonical,native=program(kind);fast=fast_candidate(kind)
        if fast==original:raise ValueError(("predecessor acceptance is unavailable",kind))
        regular=ROOT/"tmp/strength-vectors/flow/new-fixtures"
        warrior=ROOT/"tmp/strength-vectors/flow-tuning/fixtures"
        fixtures=[("purchased-save-256",regular/f"new-card-{kind}-256.json"),
                  ("purchased-save-8192",regular/f"new-card-{kind}-8192.json"),
                  ("mixed",regular/f"new-card-{kind}-2048.json"),("weapon-state-control",warrior/f"new-card-{kind}-8192.json")]
        checks=[]
        with ExitStack() as st:
            streams=[Stream(f) for f in (original,fast)]
            for stream in streams:st.callback(stream.close)
            for label,file in fixtures:
                sample=json.loads(file.read_bytes());jobs=sample["jobs"];trials=sample["trials"];seed=sample["seed"]
                actual=[[],[]];cpu=[[],[]];ref=None;digest_results=None
                loops=5 if label=="purchased-save-8192" else 1
                # The high-resolution decision is based on at least five full
                # repetitions per pair and child CPU time as well as wall time.
                for order in ((0,1),(1,0),(0,1),(1,0),(0,1),(1,0)):
                    for mode in order:
                        tic=time.perf_counter();initial=node_cpu_seconds(streams[mode])
                        for repeat in range(loops):
                            v=streams[mode](jobs,trials,seed)
                            raw=json.dumps(v,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
                            if ref is None:ref=raw;digest_results=hashlib.sha256(ref).hexdigest()
                            if ref!=raw:raise ValueError(("the two complete ordered results differ",kind,label,mode))
                        cpu[mode].append((node_cpu_seconds(streams[mode])-initial)/loops)
                        actual[mode].append((time.perf_counter()-tic)/loops)
                before,after=[median(row[1:]) for row in actual]
                slow_cpu,quick_cpu=[median(row[1:]) for row in cpu]
                checks.append(dict(fixture=label,source_sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
                    jobs=len(jobs),trials=trials,seed=seed,payment_events=sum(bool(e.get("scc")) for j in jobs for rr in j["turns"] for e in rr),
                    original=actual[0],cached=actual[1],median_original=before,median_cached=after,speed_ratio=before/after,
                    cpu_original=cpu[0],cpu_cached=cpu[1],cpu_ratio=slow_cpu/quick_cpu if quick_cpu else None,repeats_per_pair=loops,
                    ordered_result_sha256=digest_results))
        charged=[r for r in checks if r["fixture"]=="purchased-save-8192"]
        results[canonical]={"native":native,"local_fast_sha256":hashlib.sha256(fast.read_bytes()).hexdigest(),
            "canonical_fast_sha256":fast.name.partition("simulate-portable-save-")[2].partition(".")[0],"cases":checks,
            "admitted":all(r["payment_events"] and r["speed_ratio"]>1.05 and (r["cpu_ratio"] or 0)>1.05 for r in charged)}
    receipt={"host":"NERO-FLOW","kernels":results,"basis":"same three-file slow closure; only previously certified orb import location normalized; complete real ordered outputs verified"}
    root=Path(root);f=root/"damage-flow-save-cache-controls.json";part=f.with_suffix(".new");part.write_text(json.dumps(receipt,indent=2),"utf8");os.replace(part,f)
    return receipt
