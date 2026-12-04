"""Observed ready-at-initiative and after-use recharge opportunities on the measured Biomancer."""
from collections import Counter,defaultdict
import argparse
import gzip
import json
from pathlib import Path
from .core import *
from .current import store_path
from .heliana import BIOMANCY
from strength.storage import write_json


def collect(stage):
    groups=defaultdict(Counter);sources={};rule=None
    names=("first","first_ready","next","next_ready","following_previous_use","made_again","actual_activations","rest_reloads")
    for lv in range(14,21):
        file=store_path(BIOMANCY,lv);r=json.loads(gzip.decompress(file.read_bytes()))
        if r["mismatches"] or r["samples"]!=512 or len(r["days"])!=20:raise ValueError((lv,"unconfirmed five-day world"))
        if rule is None:rule=r["physical_sources"]
        if rule!=r["physical_sources"]:raise ValueError(("inconsistent capsule physics",lv))
        for name,sig in rule.items():
            if name=="executable":continue
            if name=="shared_choice_functions":
                from .heliana import shared_choice_signature
                if shared_choice_signature()!=sig:raise ValueError((lv,"changed shared choice rules"))
                continue
            src=ROOT/"strength/damage/printed_choices.py" if name=="shared_choices" else Path(__file__).with_name(name)
            if sha(src)!=sig:raise ValueError((lv,"changed source",name))
        sources[str(lv)]={"outcomes_sha256":sha(file),"fixed_inputs":r["before_after_inputs"]}
        for di,team,rep,prior,policy,b,a,source in r["days"]:
            if len(a)!=21:raise ValueError((lv,di,"real capsule event counters missing"))
            for label in (f"T{tier(lv)}",f"level.{lv}",f"T{tier(lv)}.day.{di}"):
                for n,x in zip(names,a[13:],strict=True):groups[label][n]+=round(x*r["samples"])
    for v in groups.values():
        for label,num,den in (("first_verified_share","first_ready","first"),("later_entry_share","next_ready","next"),("recharge_after_previous_use_share","made_again","following_previous_use")):
            v[label]=v[num]/v[den] if v[den] else None
    result={"complete":True,"identity":BIOMANCY,"stage_levels":{"T3":[14,15,16],"T4":[17,18,19,20]},"observations":{k:dict(v) for k,v in groups.items()},
            "interpretation":"真实参战入口按出现次数合计。上场未用而携带的胶囊可出现在后续入口；只有前场已用并重新制作才计入恢复率。无样本为null。",
            "sources":sources,"rules":rule,"seeds":[870251,431887],"subjects":["mixed","bard"],"each":512}
    path=Path(stage)/"function-biomancy-windows.json";write_json(path,result)
    print(sha(path),dict(groups["T3"]),dict(groups["T4"]))


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("stage",type=Path);collect(p.parse_args().stage)
