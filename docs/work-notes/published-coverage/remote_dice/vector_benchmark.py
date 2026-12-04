"""Exact distributed replay, ordered responses and injected transport failure on current vector cards."""
from __future__ import annotations
from hashlib import sha256
import json
from pathlib import Path
import statistics
import sys
import time
from unittest.mock import patch

from vector_service import AREA,END,write,status
from remote_dice.session import config
from remote_dice.stream import RemoteStream,entry,work_units
from extension_damage_kernel import Stream

def encoded(rows):
    return json.dumps(rows,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode("utf8")

def benchmark(files):
    series=[];faults=[]
    for name in files:
        path=Path(name)
        d=json.loads(path.read_bytes());script=Path(d["kernel"]);n=d["trials"];seed=d["seed"];jobs=d["jobs"]
        spec=entry(config(),script)
        if not spec:raise ValueError(("unregistered numeric program",script))
        local=Stream(script);flow=RemoteStream(script,Stream,endpoint=END,min_jobs=1,min_units=0)
        def run(runner):
            t=time.perf_counter();out=runner(jobs,n,seed)
            return encoded(out),time.perf_counter()-t
        try:
            ref,lcold=run(local);got,rcold=run(flow)
            assert got==ref and flow.remote_calls==1 and flow.fallbacks==0
            samples={"local":[],"flow":[]}
            for repeat in range(3):
                for mode,r in ([("local",local),("flow",flow)] if repeat%2==0 else [("flow",flow),("local",local)]):
                    raw,sec=run(r);assert raw==ref
                    samples[mode].append(sec)
            assert (flow.remote_calls,flow.fallbacks,flow.local_calls)==(4,0,0)
            med={k:statistics.median(v) for k,v in samples.items()}
            series.append({"fixture":path.name,"inputSHA256":sha256(path.read_bytes()).hexdigest(),"physics":d["physics"],
              "remoteKernel":spec["key"],"seed":seed,"trials":n,"jobs":len(jobs),"units":work_units(jobs,n),
              "localCold":lcold,"flowFirst":rcold,"timings":samples,"median":med,"localOverFLOW":med["local"]/med["flow"],
              "allOrderedNumericRowsSHA256":sha256(ref).hexdigest()})
            # An authentic, complete outer frame with an internally truncated
            # first result must retry the whole input locally under the same seed.
            for fault in ("connection-lost","short-inner-row"):
                injected=RemoteStream(script,Stream,endpoint=END,min_jobs=1,min_units=0)
                try:
                    def fail(*_args,**_kwargs):
                        if fault=="connection-lost":raise ConnectionError("injected disconnect")
                        damaged=json.loads(ref);damaged[0]=damaged[0][:-1];payload=encoded(damaged)
                        return {"raw":payload.decode(),"sha256":sha256(payload).hexdigest()}
                    with patch("remote_dice.stream.request",side_effect=fail):reply,_=run(injected)
                    assert reply==ref and (injected.local_calls,injected.fallbacks,injected.remote_calls)==(1,1,0)
                    faults.append({"fixture":path.name,"fault":fault,"sameWholeBatchSHA256":sha256(reply).hexdigest(),"actualFallbacks":1})
                finally:injected.close()
        finally:flow.close();local.close()
    snap=status();assert snap["shared"] and snap["workers"]==8 and snap["remote"]
    result={"release":"5etools-src v2.41.4","scope":"numeric events on current vector cards","endpoint":str(END),"fixtures":series,
            "injectedFaults":faults,"broker":snap,"totalQuota":16,"physicalNodes":8}
    write("vector-benchmark.json",result)
    for row in series:print(row["fixture"],row["jobs"],row["localOverFLOW"],row["allOrderedNumericRowsSHA256"])
    print("verified",len(faults),"full local fallbacks")

if __name__=="__main__":benchmark(sys.argv[1:])
