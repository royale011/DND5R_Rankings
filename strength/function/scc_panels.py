"""Resume disjoint new-vector SCC controlled-panel confirmations at the level/subject boundary."""
from __future__ import annotations
import argparse
from collections import defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
import zlib
from .core import *
from .store import FunctionStore
from strength.storage import atomic_bytes


def revision():
    paths=[Path(__file__).with_name("control_worker.py"),PUB/"barbs_profiles.py",PUB/"parity_probe_cards.py",
           PUB/"parity_official_probes.py",PUB/"official_paid_controls.py",PUB/"barbs_control.py"]
    modules=[p.read_bytes() for p in paths]
    # This dispatch-only, pre-measurement stop never touches an evaluated arm.
    # Keep the byte identity of every scoring operation and prior receipt.
    for nl in (b"\n",b"\r\n"):
        marker=nl.join((b"    from .panel_process import leave_reassigned_worker",b"    leave_reassigned_worker()",b""))
        modules[0]=modules[0].replace(marker,b"")
    return hashlib.sha256(b"\0".join(modules)).hexdigest()


def path_for(output,co,who,lv):
    return output/"cards"/f"L{lv:02}"/(str(co)+"-"+hashlib.sha256(who.encode()).hexdigest()[:22]+".json.gz")


def read(path):return json.loads(gzip.decompress(path.read_bytes()))


def freeze(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    atomic_bytes(path,gzip.compress(packed(value).encode(),compresslevel=5,mtime=0))


def candidates(store,lv):
    db=store.shards[tier(lv)]
    need=set();draws=defaultdict(set);active=set()
    inverse={i["id"]:k for k,i in store.names.items()}
    for co,a,cs in db.execute("SELECT cohort,actor,choices FROM selection WHERE lv=? AND weight>0",(lv,)):
        ids=json.loads(zlib.decompress(cs));draws[co,inverse[a]].update(ids);need.update(ids)
    facets={}
    def get(pair):
        isref,arg=pair
        if not isref:return arg
        if arg not in facets:
            row=db.execute("SELECT value FROM facet WHERE id=? LIMIT 1",(arg,)).fetchone()
            facets[arg]=json.loads(zlib.decompress(row[0]))
        return facets[arg]
    requested=sorted(need)
    for start in range(0,len(requested),350):
        group=requested[start:start+350];m=",".join("?" for _ in group)
        for i,blob in db.execute(f"SELECT id,profile FROM choice WHERE id IN ({m}) GROUP BY id",group):
            raw=json.loads(zlib.decompress(blob))
            if any("Silvery Barbs" in get(raw[key]) for key in ("known","free","arcanum","mastery","shortBook","longBook","flex") if key in raw):
                active.add(i);continue
            if "sccEnspelledStaff" in get(raw["gear"]):active.add(i);continue
            pub=raw.get("publication")
            if isinstance(pub,dict):
                equipment=get(pub["equipment"]) if "equipment" in pub else None
                if equipment and "Silvery Barbs" in equipment.get("spell",()):active.add(i)
    return {(co,who):len(ids&active) for (co,who),ids in draws.items()}


def arm(co,who,lv,mode):
    request={"cohort":co,"identity":who,"level":lv,"mode":mode,"flags":[]}
    run=subprocess.run([sys.executable,"-B","-m","strength.function.control_worker"],cwd=ROOT,input=packed(request).encode(),
                       capture_output=True,check=False)
    if run.returncode:raise ValueError((who,lv,mode,run.stderr.decode(errors="replace")[-1800:]))
    data=json.loads(run.stdout.splitlines()[-1])["panel"]
    if len(data)!=3 or any(len(a)!=11 or any(len(row)!=4 or any(not 0<=x<=1+1e-8 for x in row) for row in a) for a in data):
        raise ValueError(("invalid absolute joint panel",who,lv,mode))
    return data


def one(root,who,lv,co,output,source):
    target=path_for(output,co,who,lv)
    if target.is_file():
        value=read(target)
        if value.get("source")==source and value.get("complete") and value["joint_sha256"]==hashlib.sha256(packed(value["arms"]).encode()).hexdigest():
            return False
    arms={}
    for mode in ("on","off"):
        cache=output/"arms"/f"L{lv:02}"/(target.name+"."+mode)
        if cache.is_file():
            partial=read(cache)
            if partial.get("source")==source and partial["sha256"]==hashlib.sha256(packed(partial["outcome"]).encode()).hexdigest():
                arms[mode]=partial["outcome"];continue
        v=arm(co,who,lv,mode);arms[mode]=v
        freeze(cache,{"source":source,"outcome":v,"sha256":hashlib.sha256(packed(v).encode()).hexdigest()})
    h=hashlib.sha256(packed(arms).encode()).hexdigest()
    freeze(target,{"source":source,"who":who,"lv":lv,"cohort":co,"complete":True,"arms":arms,"joint_sha256":h,
                   "meaning":"full actual cards for candidate, ordinary and Bard reinstantiated separately under both legal regimes"})
    print("accepted",co,who,lv,h,flush=True)
    return True


def main():
    p=argparse.ArgumentParser();p.add_argument("stage",type=Path);p.add_argument("output",type=Path)
    p.add_argument("--levels",nargs="+",type=int,required=True)
    p.add_argument("--resident",action="store_true")
    a=p.parse_args();source=revision();a.output.mkdir(parents=True,exist_ok=True)
    with FunctionStore(a.stage) as store:
      for lv in a.levels:
        seal=a.output/"levels"/f"level-{lv}.json.gz"
        if seal.is_file() and read(seal).get("source")==source:continue
        global arm
        standard=arm
        pair=None
        if a.resident:
            from .panel_process import Pair
            pair=Pair()
            trusted=set()
            calls=defaultdict(int)
            fallback=[False]
            def guarded(co,who,level,mode):
                family=(co==0,mode)
                if fallback[0]:return standard(co,who,level,mode)
                try:
                    values=pair.arm(co,who,level,mode)
                except (RuntimeError,BrokenPipeError) as e:
                    pair.close();fallback[0]=True
                    print("cache declined",co,who,level,mode,str(e)[-650:],flush=True)
                    return standard(co,who,level,mode)
                calls[family]+=1
                if family not in trusted or calls[family]%64==0:
                    target=path_for(a.output,co,who,level)
                    previous=read(target)["arms"][mode] if target.is_file() and read(target).get("source")==source else standard(co,who,level,mode)
                    if packed(previous)!=packed(values):
                        pair.close();fallback[0]=True
                        print("cache declined",co,who,level,mode,"absolute value mismatch",flush=True)
                        return previous
                    trusted.add(family)
                    print("cache-control",level,co,who,mode,hashlib.sha256(packed(values).encode()).hexdigest(),flush=True)
                return values
            arm=guarded
        first="Bard" if lv%2 else "Wizard"
        one(a.stage,first,lv,0,a.output,source)
        scope=candidates(store,lv)
        old=sorted((co,k,n) for (co,k),n in scope.items() if k in store.names)
        freeze(a.output/"scope"/f"level-{lv}.json.gz",{"source":source,"level":lv,"actual_prepared_or_permitted_book":[list(row) for row in old]})
        for co,k,n in old:
            if not n:continue
            if k not in (REF,FIXED) and not store.names[k]["public"] and not k.endswith(PAID) and not k.startswith("base:@shelf/"):continue
            if co==0 and k not in (REF,FIXED) and not store.names[k]["official"]:continue
            if co==3 and k not in ("Gunslinger/Spellslinger/ValdaGunslinger [关联出版物·仅换燃烧之手]",REF,"Bard"):continue
            if k==FIXED and co==1:continue
            one(a.stage,k,lv,co,a.output,source)
        freeze(a.output/"levels"/f"level-{lv}.json.gz",{"source":source,"level":lv,"complete":True,"cards":len(old)})
        print("level complete",lv,flush=True)
        if pair is not None:pair.close();arm=standard


if __name__=="__main__":main()
