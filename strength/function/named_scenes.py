"""Run the manuscript character on each of the five actual days and seventeen actual duties."""
from __future__ import annotations
import argparse
import gzip
import hashlib
import json
import time
from pathlib import Path
import sqlite3
from .core import *
from .arcana import THEURGY
from .replay import options,envelope,packet,execute
from .kernel import materialize
from .named_profiles import raw
from .store import FunctionStore
from strength.damage.named_cards import card
from strength.storage import atomic_bytes


def program_for(source):
    from .steel import MANUSCRIPT
    return 'named:steel' if source['id']==MANUSCRIPT and source['subclasses'].get('Artificer')=='Battle Smith' else 'named'


def addr(key,variant,lv):
    sig=hashlib.sha256(packed([key,variant]).encode()).hexdigest()[:20]
    return ROOT/"tmp/strength-vectors/function-builds"/f"L{lv:02}"/(sig+".scenes.gz")


def request(store,key,variant,lv,n, *, historical=False):
    source=card(store.root,key,lv,variant);t=tier(lv);first=5*(t-1)
    # Only the common reference and rear families are taken from this 512-world.
    # The entire first-seat roster and every one of its 16 lotteries are replaced.
    _,req=packet(store,THEURGY,lv,"standard","mixed",options(envelope({})),task=f"day.{first}",samples=n,screen=min(48,n),trace_samples=0)
    positive=set()
    for role in ("reference","bard"):
        positive.update(i for period in req["families"][role] for stock in period for ids,p in stock if p>0 for i in ids)
    numbers=sorted(positive);mapper={i:j for j,i in enumerate(numbers)}
    profiles=[req["profiles"][i] for i in numbers]
    for role in ("reference","bard"):
        req["families"][role]=[[[[[mapper[i] for i in ids],w] for ids,w in stock] for stock in period] for period in req["families"][role]]
    hero=raw(source,req["world"],historical=historical);ix=len(profiles);profiles.append(hero)
    req.update(profiles=profiles,vectorArcana=False)
    req["families"]["candidate"]=[[[[[ix],1.]] for _ in range(4)] for _ in range(4)]
    req["identities"]["candidate"]=key+("|"+variant if variant!="default" else "")
    # Enumerate the actual tasks without consulting a previously measured replacement.
    from .cold import coordinates
    fields={(i,b,int(locked)) for kind,i,b,locked,_,_ in coordinates(lv) if kind=="field"}
    jobs=[];labels=[]
    for di in range(first,first+5):
        for sh,team in enumerate(("mixed","bard")):
            for rep,seed in enumerate((870251,431887)):
                jobs.append({"kind":"day","task":di,"days":[di],"team":team,"seed":seed,"train":(290117,913991)[rep],"policies":[0,1,2,3]})
                labels.append(("day",di,sh,rep))
    for i,branch,held in sorted(fields):
        for j,seed in enumerate((1512201,8804107)):
            jobs.append({"kind":"field","task":i,"branch":branch,"locked":bool(held),"seed":seed,"train":492713,"policies":[2,0,1] if i<3 else [0]})
            labels.append(("field",i,branch,held,j))
    req.update(jobs=jobs,seats=["candidate"])
    return source,req,labels


def measure(store,key,variant,lv,n=512,reference=False):
    source,q,labels=request(store,key,variant,lv,n);program='named' if reference else program_for(source);physical=materialize(store,program).name
    input_sha=hashlib.sha256(packed([source,q,physical,n]).encode()).hexdigest()
    path=addr(key,variant,lv)
    if n!=512:path=path.with_suffix(f".smoke{n}.gz")
    if reference:path=path.parent/"fixed-reference.scenes.gz"
    if path.is_file():
        previous=json.loads(gzip.decompress(path.read_bytes()))
        if previous.get("input_sha")==input_sha:return "certified"
    if reference:q["seats"]=["reference","bard"]
    t0=time.perf_counter();data=execute(store,(program,q))
    actual=[[*coord,r["seats"]] for coord,r in zip(labels,data,strict=True)]
    wrong=[]
    if reference and n==512:
        for *coord,out in actual:
            if coord[0]=="day":
                di,s,rep=coord[1:];expected=store._data(1,REF,lv,"standard",0)[0][di,s,rep]
                got=out["reference"]["mean"]
                tests=[expected[k] for k in ("success","combat","civil","primary_rate","secondary_rate","both_rate")]
                if max(abs(a-b) for a,b in zip(tests,got[:6],strict=True))>2e-9:wrong.append((coord,tests,got[:6]))
            else:
                ix,b,h,rep=coord[1:]
                for role,actor in (("reference",REF),("bard",FIXED)):
                    fields=store._data(1,actor,lv,"standard",0)[1]
                    if not fields and actor==FIXED:fields=store._data(1,"Bard",lv,"standard",0)[1]
                    r=fields[ix,b,h][("a","b")[rep]];got=out[role]["mean"][0]
                    if abs(r-got)>2e-9:wrong.append((coord,role,r,got))
    result={"identity":key,"variant":variant,"level":lv,"source":source["source_sha256"],"character_sha":hashlib.sha256(packed(source).encode()).hexdigest(),
            "physical":physical,"input_sha":input_sha,"samples":n,"screen":min(48,n),"absolute":actual,"errors":wrong,
            "source_chronology":source["levels"],"source_line":source["progression_line"],"seconds":time.perf_counter()-t0}
    dest=path if not wrong else path.with_suffix(".unmatched.gz")
    dest.parent.mkdir(parents=True,exist_ok=True);atomic_bytes(dest,gzip.compress(packed(result).encode(),mtime=0))
    if wrong:raise ValueError(("named baseline ordinary/Bard mismatches",lv,wrong[:4]))
    return result["seconds"]


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("stage",type=Path);p.add_argument("--levels",nargs="+",type=int,default=list(range(1,21)))
    p.add_argument("--samples",type=int,default=512);p.add_argument("--keys",nargs="+");p.add_argument("--references",action="store_true")
    a=p.parse_args()
    with FunctionStore(a.stage) as f,sqlite3.connect((a.stage/"damage-build-cards.sqlite3").resolve().as_uri()+"?mode=ro",uri=True) as db:
        for lv in a.levels:
            for k,v in db.execute("SELECT id,variant FROM build WHERE level=? ORDER BY id,variant",(lv,)):
                if a.keys and not any(s in k for s in a.keys):continue
                print(k,v,lv,measure(f,k,v,lv,a.samples,a.references),flush=True)
                if a.references:break
