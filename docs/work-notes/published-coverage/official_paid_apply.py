"""Blend real, source-specific branch outcomes into a fixed comparison seat."""
from functools import cache
import json,time
from official_func_run import CACHE
from official_func_nova_ablation import read
from official_paid_choices import SHARES
from official_paid_run import SUFFIX

SCALE=1.
FROZEN_BARD={}
def location():
    flag=CACHE/"paid-official.json"
    if not flag.is_file():return None
    meta=json.loads(flag.read_text("utf8"));return CACHE/"paid-official"/meta["revision"]
def ready():
    root=location()
    if not root or not (root/"run.json").is_file() or not (root/"controls/run.json").is_file():return None
    receipt=root/"dispel.json"
    if receipt.is_file() and not json.loads(receipt.read_text("utf8"))["complete"]:return None
    return root
def wait_complete():
    root=location()
    if root:
        while not ready():time.sleep(15)
@cache
def index(root):
    meta=json.loads((root/"run.json").read_text("utf8"))
    return meta["subjects"],json.loads((root/"modes.json").read_text("utf8"))
def share(key,root,scale=None):
    roster,_=index(root);return SHARES.get(roster.get(key),0.)*(SCALE if scale is None else scale)
@cache
def alternate(root,mode,typ,lv):
    path=root/mode/typ/f"level-{lv}.json.gz"
    if not path.is_file():return {}
    doc=read(path)
    receipt=root/"dispel.json";extra=None
    if receipt.is_file():
        detail=json.loads(receipt.read_text("utf8"))
        if detail.get("complete") and detail["eligible"].get(str(lv)):
            folder=detail["field_dir"] if typ=="field" else detail["day_prefix"]+"-"+typ
            file=root/mode/folder/f"level-{lv}.json.gz"
            if file.exists():extra=read(file)
    if typ=="field":
        base={tuple(r[:5]):r for r in doc["data"]}
        if extra:base.update({tuple(r[:5]):r for r in extra["data"] if r[0].endswith(SUFFIX)})
    else:
        base={(r["key"],r["day"],r["shell"]):r for r in doc["rows"]}
        if extra:base.update({(r["key"],r["day"],r["shell"]):r for r in extra["rows"] if r["key"].endswith(SUFFIX)})
    return base
def apply(doc,folder,lv):
    root=ready()
    if folder=="field":
        for k,l,i,c,hold,_,a,b in doc["data"]:
            if k=="Bard":FROZEN_BARD[l,i,c,hold]=(a,b)
    if not root or not SCALE:return doc
    roster,modes=index(root)
    if folder=="field":
        candidates=alternate(root,"original","field",lv);new=[]
        for row in doc["data"]:
            k,l,i,c,hold,_,a,b=row
            if k not in roster:new.append(row);continue
            p=share(k,root);other=candidates[k+SUFFIX,l,i,c,hold]
            new.append([*row[:6],(1-p)*a+p*other[6],(1-p)*b+p*other[7]])
        return {**doc,"data":new}
    new=[]
    for row in doc["rows"]:
        k=row["key"]
        if k not in roster:new.append(row);continue
        p=share(k,root);mode=modes[k+"|L"+str(lv)]
        other=alternate(root,mode,folder,lv)[k+SUFFIX,row["day"],row["shell"]]
        value=[(1-p)*a+p*b for a,b in zip(row["means"],other["means"][:13])]
        out={**row,"means":value,"gain":row["gain"]+value[0]-row["means"][0],"paidShare":p,"paidPolicy":other["policy"]}
        out.pop("se",None);out.pop("blocks",None);new.append(out)
    return {**doc,"rows":new}
