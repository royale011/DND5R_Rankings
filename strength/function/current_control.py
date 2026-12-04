"""Validate and measure the eleven fixed Warlord probes, including displaced civic transport items."""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
import gzip
import json
from pathlib import Path
import sys
from .core import *
from .current import store_path,work_root
from .rules import BANNERS
from .store import FunctionStore
from strength.storage import atomic_bytes


def file(who,level):
    p=store_path(who,level)
    return p.parent/(p.name.removesuffix(".json.gz")+".control.gz")


def trial(args):
    folder,lv,only=args
    sys.path.insert(0,str(PUB))
    import legacy_checks
    from parity_probe_cards import install
    from .control_worker import _published
    install("on")
    done=0
    with FunctionStore(folder) as f:
        keys=sorted(k for k,r in f.names.items() if r["public"] and r["class_name"]=="Warlord" and k.removesuffix(LINKED).endswith("/KT-CLL"))
        for key in keys:
            if only and key not in only:continue
            path=file(key,lv)
            if path.is_file():continue
            off,c0=_published(key.removesuffix(LINKED),lv,key.endswith(LINKED),())
            on,c1=_published(key.removesuffix(LINKED),lv,key.endswith(LINKED),tuple(BANNERS))
            _,_,prior=f._data(1,key,lv,"standard",0)
            changes=[]
            for i in range(11):
                for j in range(4):
                    if abs(off[i][j]-prior["panel"][i][j])>2e-8:
                        changes.append((i,j,off[i][j],prior["panel"][i][j]))
            for i in range(4):
                if abs(prior["civil"][i+2]-c0[i])>2e-8:changes.append(("transport",i,c0[i],prior["civil"][i+2]))
            data={"identity":key,"level":lv,"before":off,"after":on,"transport_before":c0,"transport_after":c1,
                  "mismatch":changes,"reused_ward_alarm_and_deeds":"the original special probes instantiate the no-external-package card; same fixed subject and peers"}
            dest=path if not changes else path.with_suffix(".mismatch.gz")
            dest.parent.mkdir(parents=True,exist_ok=True)
            atomic_bytes(dest,gzip.compress(packed(data).encode(),compresslevel=5,mtime=0))
            if changes:raise ValueError(("source-faithful controlled baseline differs",key,lv,changes[:4]))
            done+=1
    return lv,done


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("folder",type=Path);p.add_argument("--workers",type=int,default=3)
    p.add_argument("--levels",nargs="+",type=int,default=list(range(5,21)));p.add_argument("--keys",nargs="+")
    a=p.parse_args()
    with ProcessPoolExecutor(a.workers,max_tasks_per_child=1) as pool:
        for fut in as_completed([pool.submit(trial,(a.folder,lv,a.keys)) for lv in a.levels]):print(*fut.result(),flush=True)
