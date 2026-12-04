"""Paid candidate Bard and three martial comparators in the no-Nova control."""
from functools import cache
import json,time
from official_paid_apply import ready,share,alternate
from official_paid_run import SUFFIX
from official_func_nova_ablation import read
from official_func_controls import HERE
from shared import rows

def endpoint():
    root=ready()
    if root:
        while not (root/"nova-guard/run.json").is_file() or not (root/"bard-count.json").is_file():time.sleep(10)
    return root
@cache
def records(root,mode,folder,lv):
    if folder=="field":filename="bard-count-field" if mode=="on" else "nova-field"
    else:filename=({"measured":"bard-count-a","repeat":"bard-count-b"} if mode=="on" else {"measured":"nova-measured","repeat":"nova-repeat"})[folder]
    if mode=="off":src="off"
    elif folder=="field":src="original"
    else:src=json.loads((root/"modes.json").read_text("utf8"))["Bard|L"+str(lv)]
    doc=read(root/src/filename/f"level-{lv}.json.gz")
    if folder=="field":return {tuple(r[:5]):r for r in doc["data"]}
    return {(r["key"],r["day"],r["shell"]):r for r in doc["rows"]}
@cache
def guards(root):
    maps=[]
    for path in (root/"controls/ward-levels.csv.gz",root/"nova-guard/ward-levels.csv.gz"):
        m={}
        for r in rows(path):
            k=r["身份"]
            if k.endswith(SUFFIX):
                m[k.removesuffix(SUFFIX),int(r["等级"]),int(r["保留主动作和专注"]),r["危险"],r["站位"],r["火力"]]=(
                    float(r["综合任务达成"]),float(r["独立护持交付"]))
        maps.append(m)
    return tuple(maps)
