"""Read confirmed stage policies without using a confirmation outcome to select one."""
from functools import cache
from pathlib import Path
import json,time
from official_func_run import CACHE
from official_func_nova_ablation import read
from common import tier

def location():
    req=CACHE/"nova-policy-request.json"
    if not req.exists():return None
    info=json.loads(req.read_text("utf8"));return CACHE/"nova-policy"/info["revision"]
def wait_complete():
    root=location()
    if root:
        while not (root/"run.json").exists():time.sleep(12)
def completed():
    root=location();return root if root and (root/"run.json").is_file() else None
@cache
def index(root):
    return json.loads((root/"choices.json").read_text("utf8")),json.loads((root/"eligibility.json").read_text("utf8"))
@cache
def alternatives(root,mode,stage,lv):
    path=root/mode/stage/f"level-{lv}.json.gz"
    if not path.is_file():return {}
    return {(r["key"],r["day"],r["shell"]):r for r in read(path)["rows"]}

def strategy(root,k,lv):
    choices,active=index(root)
    if not active[str(lv)] or k not in set(active[str(lv)])|{"Ref","Bard"}:return "original"
    return choices[k+"|"+str(tier(lv))]

def apply(doc,stage,lv):
    root=completed()
    if not root:return doc
    local=[]
    for orig in doc["rows"]:
        k=orig["key"];mode=strategy(root,k,lv)
        r=orig if mode=="original" else alternatives(root,mode,stage,lv)[k,orig["day"],orig["shell"]]
        local.append({**r,"means":r["means"][:13],"spellPlan":mode})
    ref={(r["day"],r["shell"]):r for r in local if r["key"]=="Ref"}
    for r in local:
        b=ref[r["day"],r["shell"]]
        r["gain"]=r["means"][0]-b["means"][0]
        # Previous within-policy paired blocks do not represent two teams
        # after the counterfactual independently picked a different policy.
        if r["spellPlan"]!=b["spellPlan"]:r.pop("se",None);r.pop("blocks",None)
    from official_guardians_apply import apply as ongoing
    return ongoing({**doc,"rows":local},stage,lv)

def usage(original,stage,lv,key):
    root=completed()
    if not root:return original
    k,d,s=key;mode=strategy(root,k,lv)
    selected=original if mode=="original" else alternatives(root,mode,stage,lv)[key]
    from official_guardians_apply import row as ongoing
    return ongoing(selected,stage,lv,key)
