"""Emit the original fixed-card and formation layouts for the staged SCC transaction."""
from collections import defaultdict
import argparse
import csv
import gzip
import json
import math
from official_damage_barbs_inputs import HERE,OUT,SCRATCH,original,key_digest,rows
from official_damage_barbs_full import revision
from official_damage_barbs_publish import load,stream_table
from official_damage_barbs_run import stamp
from dpr.resource_matrix.scoring import VIEWS
from dpr.resource_matrix.model import CN,LANES

def head(path):
    with gzip.open(path,"rt",encoding="utf-8-sig",newline="") as f:return next(csv.reader(f))
def mean(branches,field):
    values=[get(v,field) for _,v in branches]
    if all(v==values[0] for v in values):return values[0]
    return math.fsum(w*v for (w,_),v in zip(branches,values))
def get(d,field):
    for k in field.split("/"):d=d[k]
    return d
def label(branches,field):
    names=defaultdict(float)
    for w,v in branches:names[str(get(v,field))]+=w
    if len(names)==1:return next(iter(names))
    return " / ".join(f"{n} {100*w:.4f}%" for n,w in sorted(names.items(),key=lambda i:-i[1]))
def emit(complete=False):
    from official_dpr_party_policies import apply
    folder=SCRATCH/("full-"+revision()[:16]);pf=SCRATCH/("personal-"+stamp()[:16])
    old=original();index={(k,l) for k,l,_ in old}
    measured=OUT/("official-barbs-dpr-levels.csv.gz" if complete else "official-barbs-dpr-full-ready-levels.csv.gz")
    accepted={(r["身份"],int(r["等级"]),r["lane"]) for r in rows(measured)} if measured.exists() else set()
    alias=next(k for k,l in index if k.startswith("Fighter/Eldritch Knight/"))
    locations={p.name:p for p in folder.glob("*.json.gz")};pn=0;dn=0;cells=0
    prefix="dpr-" if complete else "official-barbs-dpr-compatible-ready-"
    from official_damage_barbs_parent import asset
    ph=head(asset("dpr-measured-profiles.csv.gz"));dh=head(asset("dpr-formation-profiles.csv.gz"))
    with stream_table(OUT/(prefix+"measured-profiles.csv.gz"),ph) as pw,stream_table(OUT/(prefix+"formation-profiles.csv.gz"),dh) as dw:
        for k,lv in sorted(index):
            basename=key_digest("EldritchKnight" if k==alias else k)[:18]+f"-{lv}.json.gz"
            if basename not in locations:continue
            d=apply(load(locations[basename]),'official',complete)
            by=defaultdict(list);charges={};per={}
            ppath=pf/(key_digest(k)[:18]+f"-{lv}.json.gz")
            if ppath.is_file():
                from official_damage_barbs_reserved import applicable,receipt
                saved=load(ppath)
                if not applicable(k,lv) or saved.get("sourceReaction")==receipt():
                    for opt,w,lane,base,new,_,_ in saved["parts"]:per[opt,lane]=(base,new)
            for opt,on,w,joint,lane,h in d["records"]:
                by[opt,lane].append((on,joint/w,h,d["values"][h]));charges[opt]=w
            oldN=None
            if not d["paidFraction"]:
                from official_damage_barbs_baseline import class_level
                oldN=class_level(d["cls"],lv)
            for (opt,lane),bs in sorted(by.items(),key=lambda x:(x[0][0],LANES.index(x[0][1]))):
                if (k,lv,lane) not in accepted:
                    if complete:raise ValueError(("等级分项未通过独立核对",k,lv,lane))
                    continue
                if d["paidFraction"] and (opt,lane) not in per:
                    if complete:raise ValueError(("兼容表缺独立本人签名",k,lv,opt,lane))
                    continue
                branches=[(p,v) for _,p,_,v in bs];w=charges[opt];name=opt;source=key_digest([(on,p,h) for on,p,h,v in bs])
                count=0
                for on,part,h,v in bs:
                    ds={n:cell for n,cell in v["deployments"].items() if any(cell["weights"].values())}
                    if not ds:ds={"ordinary":{**v,"weights":dict.fromkeys(("base","scarce","rich","extreme"),1.)}}
                    for form,x in sorted(ds.items()):
                        mass=x["weights"];values=[]
                        for n in ("N","own","A","Xt","sacrifice"):
                            value=x[n];values.extend((value["raw"]-value["unitRaw"],value["unitRaw"],
                                value["damage"]-value["unitDamage"],value["unitDamage"],value["attributed"],value["route"]))
                        dw((k,lv,CN[lane],name,opt,w,("已备银光／" if on else "未备银光／")+form,
                           *(part*mass[n] for n in ("base","scarce","rich","extreme")),x["base"],x["base"]-x["unit"],x["unit"],*values))
                        count+=1;dn+=1
                personal=[]
                for i,(n,field) in enumerate((("N","attributed"),("own","attributed"),("N","pct"),("own","pct"))):
                    if (opt,lane) in per:
                        b,a=per[opt,lane];p=d["paidFraction"]
                        v=b[i] if b[i]==a[i] else math.fsum(((1-p)*b[i],p*a[i]))
                    elif oldN and (k if k!=alias else "EldritchKnight") in oldN:
                        v=oldN[k if k!=alias else "EldritchKnight"][opt][lane][n][field]
                    else:v=mean(branches,n+"/"+field)
                    personal.append(v)
                base=mean(branches,"base");unit=mean(branches,"unit")
                vals=[]
                for n in VIEWS:
                    vals.extend((mean(branches,n+"/raw"),mean(branches,n+"/damage"),
                      personal[("N","own").index(n)] if n in ("N","own") else mean(branches,n+"/attributed"),label(branches,n+"/route")))
                pw((k,lv,CN[lane],name,opt,w,base,base-unit,unit,mean(branches,"noLongPrep"),mean(branches,"scarce"),
                    mean(branches,"rich"),personal[2],personal[3],count,d["cls"],source,int(any("银光" in v["A"]["route"] for _,v in branches)),*vals))
                pn+=1
            cells+=6
    if complete and cells!=18360:raise ValueError(("兼容表未齐",cells))
    print("兼容固定配置与编队",pn,dn,flush=True)
    return pn,dn
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--complete",action="store_true");emit(p.parse_args().complete)
