"""Read the isolated Spirit Guardians correction on eligible encounter paths."""
from functools import cache
import json,time
from official_func_run import CACHE
from official_func_nova_ablation import read
def location():
    flag=CACHE/"guardians.json"
    if not flag.exists():return None
    return CACHE/"guardians"/json.loads(flag.read_text("utf8"))["revision"]
def ready():
    folder=location();return folder if folder and (folder/"run.json").is_file() else None
def wait_complete():
    root=location()
    if root:
        while not (root/"run.json").exists():time.sleep(10)
@cache
def lookup(folder):
    return json.loads((folder/"run.json").read_text("utf8")),json.loads((folder/"modes.json").read_text("utf8"))
@cache
def cells(folder,mode,batch,lv):
    p=folder/mode/batch/f"level-{lv}.json.gz"
    return {(r["key"],r["day"],r["shell"]):r for r in read(p)["rows"]} if p.is_file() else {}
def row(original,batch,lv,key,force=None):
    folder=ready()
    if not folder:return original
    meta,modes=lookup(folder);k,d,s=key
    if k not in meta["subjects"][str(lv)]:return original
    mode=force or modes[k+"|"+str(lv)]
    options=cells(folder,mode,batch,lv)
    if key not in options and force=="off" and lv<7:mode="original";options=cells(folder,mode,batch,lv)
    if key not in options:
        # A full forced-off lookup is needed only for the focal Clerics
        # and published base comparisons. Other subjects use their locked mode.
        raise KeyError((k,lv,d,s,mode,"没有逐级确认"))
    return {**options[key],"spellPlan":mode}
def apply(doc,batch,lv,force=None):
    if not ready():return doc
    new=[]
    for orig in doc["rows"]:
        key=orig["key"],orig["day"],orig["shell"]
        r=row(orig,batch,lv,key,force)
        new.append({**r,"means":r["means"][:13]})
    ref={(r["day"],r["shell"]):r for r in new if r["key"]=="Ref"}
    for r in new:r["gain"]=r["means"][0]-ref[r["day"],r["shell"]]["means"][0]
    return {**doc,"rows":new}
