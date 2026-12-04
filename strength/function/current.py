"""Joint Warlord portfolio runs. Both arms use the same four seats, equipment bins and clocks."""
import argparse
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
from functools import lru_cache
import time
from .core import *
from .replay import envelope,options,packet,execute,_panel_run
from .rules import BANNERS
from .store import FunctionStore
from strength.storage import atomic_bytes


def work_root():return ROOT/"tmp/strength-vectors/function-current-runs"
def store_path(key,lv):return work_root()/f"L{lv:02}"/(hashlib.sha256(key.encode()).hexdigest()[:20]+".json.gz")


@lru_cache(10)
def printed_engine(directory,label,source_hashes):
    from .kernel import materialize
    with FunctionStore(directory) as f:return materialize(f,label).name


def measure(job):
    directory,key,lv=job
    from .arcana import THEURGY
    from .heliana import TARGETS
    from .missiles import TARGETS as MM
    from .steel import KEY as SMITH
    is_arcana=key==THEURGY
    is_heliana=key in TARGETS
    is_missile=key in MM
    is_steel=key==SMITH
    physics=None
    if is_arcana:
        physics={name:sha(Path(__file__).with_name(name)) for name in ("arcana.py","arcana.mjs","driver.mjs","kernel.py")}
    if is_heliana:
        from .heliana import shared_choice_signature
        physics={name:sha(Path(__file__).with_name(name)) for name in ("heliana.py","heliana_runtime.mjs","heliana_kernel.py")}
        physics["shared_choice_functions"]=shared_choice_signature()
    if is_missile:physics={name:sha(Path(__file__).with_name(name)) for name in ("missiles.py","missiles.mjs")}
    if is_steel:
        from .official_plans import SOURCE
        physics={name:sha(Path(__file__).with_name(name)) for name in ("steel.py","steel_runtime.mjs","official_plans.py")}
        physics["fixed_holy_nova_preparations"]=sha(SOURCE)
    if is_heliana or is_missile or is_steel:
        label="standard:steel" if is_steel else "standard:missiles" if is_missile else "standard:heliana"
        physics["executable"]=printed_engine(directory,label,tuple(sorted(physics.items())))
    path=store_path(key,lv)
    if path.is_file() and (not (is_arcana or is_heliana or is_missile or is_steel) or json.loads(gzip.decompress(path.read_bytes())).get("physical_sources")==physics):
        return key,lv,"already committed"
    with FunctionStore(directory) as f:
        opt=options(envelope({"resources":[] if is_arcana or is_heliana or is_missile or is_steel else [{"op":"add","id":v} for v in BANNERS.values()]}))
        signed=f.observations(key,lv,"standard",cohort=0 if is_steel else 1)
        source_days={(r["di"],r["team"],r["rep"]):r for r in signed["days"]}
        source_fields={(r["job"],r["branch"],r["locked"]):r for r in signed["fields"]}
        t=tier(lv);first=5*(t-1)
        jobs=[];labels=[]
        for d in range(first,first+5):
            for sh,team in enumerate(("mixed","bard")):
                for rep,seed in enumerate((870251,1208749 if is_steel else 431887)):
                    jobs.append({"kind":"day","task":d,"days":[d],"team":team,"seed":seed,"train":(290117,290117 if is_steel else 913991)[rep],"policies":[0,1,2,3]})
                    labels.append(("day",d,sh,rep))
        for i,c,h in sorted(source_fields):
            for rep,seed in enumerate((1512201,8804107)):
                jobs.append({"kind":"field","task":i,"branch":c,"locked":bool(h),"seed":seed,"train":492713,"policies":[2,0,1] if i<3 else [0]})
                if is_steel:jobs[-1]["screen"]=128
                labels.append(("field",i,c,h,rep))
        sides={};inputs={};requests={};started=time.perf_counter()
        for side in ("before","after"):
            if is_heliana:opt["heliana_current"]=side=="after"
            if is_missile:opt["missile_current"]=side=="after"
            if is_steel:opt["steel_current"]=side=="after"
            label,request=packet(f,key,lv,"standard","mixed",opt,task=f"day.{first}",variant=side,samples=2048 if is_steel else 512,screen=160 if is_steel else 48,trace_samples=0)
            want="standard:steel" if is_steel and side=="after" else "standard:heliana" if is_heliana and side=="after" else "standard:missiles" if is_missile and side=="after" else "standard" if is_heliana or is_arcana or is_missile or is_steel else "warlord316"
            if label!=want:raise ValueError(("wrong source for this fixed portfolio",key,label,want))
            request.update(jobs=jobs,seats=["candidate"],vectorArcana=is_arcana and side=="after")
            inputs[side]=hashlib.sha256(packed(request).encode()).hexdigest()
            requests[side]=(label,request)
        if (is_missile or is_heliana or is_steel) and path.is_file():
            older=json.loads(gzip.decompress(path.read_bytes()))
            previous=older.get("physical_sources") or {}
            if previous.get("executable")==physics["executable"] and older["before_after_inputs"]==inputs and not older["mismatches"]:
                older.setdefault("proven_equivalent_inputs",[]).append(previous)
                older["physical_sources"]=physics
                atomic_bytes(path,gzip.compress(packed(older).encode(),compresslevel=5,mtime=0))
                return key,lv,"same entire fixed requests and actual scenario program"
        for side in ("before","after"):sides[side]=execute(f,requests[side])
        days=[];fields=[]
        errors=[];diffs=0
        for index,coord in enumerate(labels):
            b=sides["before"][index]["seats"]["candidate"];a=sides["after"][index]["seats"]["candidate"]
            if coord[0]=="day":
                old=source_days[coord[1:]]
                diff=b["mean"][0]-old["success"]
                exact=all(abs(x-y)<2e-9 for x,y in zip(b["mean"][:6],(old["success"],old["combat"],old["civil"],old["primary_rate"],old["secondary_rate"],old["both_rate"]),strict=True))
                days.append([*coord[1:],b["policy"],a["policy"],b["mean"],a["mean"],old["source"]])
            else:
                old=source_fields[coord[1:-1]]
                diff=b["mean"][0]-old[("a","b")[coord[-1]]]
                exact=abs(diff)<2e-9
                fields.append([*coord[1:],b["policy"],a["policy"],b["mean"][0],a["mean"][0],old["source"]])
            if not exact:errors.append((coord,diff))
            diffs+=a["mean"]!=b["mean"] or a["policy"]!=b["policy"]
        result={"identity":key,"level":lv,"before_after_inputs":inputs,"physical_sources":physics,"samples":2048 if is_steel else 512,"screen":160 if is_steel else 48,"field_screen":128 if is_steel else 48,
                "days":days,"fields":fields,"mismatches":errors,"changed":diffs,"seconds":time.perf_counter()-started}
        destination=path if not errors else path.with_suffix(".mismatch.gz")
        destination.parent.mkdir(parents=True,exist_ok=True)
        atomic_bytes(destination,gzip.compress(packed(result).encode(),compresslevel=5,mtime=0))
        if errors:raise ValueError(("joint baseline differs from its sealed source",key,lv,len(errors),errors[:3],str(destination)))
        return key,lv,diffs


def main():
    p=argparse.ArgumentParser()
    p.add_argument("directory",type=Path)
    p.add_argument("--levels",type=int,nargs="+",default=list(range(5,21)))
    p.add_argument("--keys",nargs="+")
    p.add_argument("--workers",type=int,default=3)
    a=p.parse_args()
    with FunctionStore(a.directory) as f:
        keys=sorted(k for k,r in f.names.items() if r["public"] and r["class_name"]=="Warlord" and k.removesuffix(LINKED).endswith("/KT-CLL"))
    if a.keys:
        from .arcana import THEURGY
        from .heliana import TARGETS
        from .missiles import TARGETS as MM
        from .steel import KEY as SMITH
        for k in a.keys:
            if k not in keys and k not in (THEURGY,SMITH) and k not in TARGETS and k not in MM:raise ValueError(("no funded joint rules for this key",k))
        keys=a.keys
    tasks=[(a.directory,k,lv) for lv in a.levels for k in keys]
    with ProcessPoolExecutor(a.workers) as pool:
        active={pool.submit(measure,t):t for t in tasks}
        for task in as_completed(active):print(*task.result(),flush=True)


if __name__=="__main__":main()
