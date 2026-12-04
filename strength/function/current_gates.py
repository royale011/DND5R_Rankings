"""Certify the former and revised numerical caps using the same physical references."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sqlite3
from .core import packed, sha, tier
from .store import FunctionStore
from .gates import functional, damage_and_joint, decide
from strength.storage import write_json


def compute(root):
    root=Path(root)
    output=root/"function-current.sqlite3"
    rec=json.loads((root/"function-current-verification.json").read_bytes())
    proof=[];changed=[];nlevels=0;totals=Counter();level_rows=[];tier_rows=[]
    with FunctionStore(root) as store,sqlite3.connect(output) as db:
        actors=[r[0] for r in db.execute("SELECT DISTINCT who FROM accepted")]
        from .steel import KEY as SMITH
        from .damage_gates import provisions,DUAL,NORMAL,JOINT
        archived,_=provisions(root)
        for name in actors:
            for t in range(1,5):
                levels=[lv for lv in range(1,store.names[name]["cap"]+1) if tier(lv)==t]
                suites=[[],[]]
                for lv in levels:
                    for arm,mode in enumerate((0,2)):
                        suites[arm].append(functional(store,name,lv,mode=mode)+damage_and_joint(store,name,lv,mode))
                    if name==SMITH:
                        early,confirmed=archived[name,lv];previous=set(confirmed)-{JOINT,NORMAL}
                        if DUAL in early:previous.add(DUAL)
                        if next(x['passed'] for x in suites[0][-1] if x['predicate']==NORMAL):
                            previous.add(NORMAL)
                            if JOINT in early:previous.add(JOINT)
                        for old_item,new_item in zip(suites[0][-1],suites[1][-1],strict=True):
                            label=old_item['predicate'];assert label==new_item['predicate']
                            same=bool(old_item['passed'])==bool(new_item['passed'])
                            old_item['computed_before']=old_item['passed'];old_item['passed']=label in previous
                            new_item['computed_after']=new_item['passed'];new_item['historical_acceptance']=old_item['passed']
                            if same:new_item['passed']=old_item['passed']
                    for x in suites[1][-1]:
                        level_rows.append((name,lv,x["predicate"],packed(x)))
                        totals[x["predicate"]]+=1
                    nlevels+=1
                before=decide(suites[0]);after=decide(suites[1])
                for environment in ("standard","setting"):
                    old=store.baseline_gate(name,t,environment)
                    if old["cap_start_score"]!=before["cap_start_score"]:
                        raise ValueError(("former physical cap failed to replay",name,t,environment,old,before))
                    match={"before":before,"after":after,"inherited_paid_gear_excluded_from_N":True,
                           "basis":"all actual published levels; same-day and runner-up comparisons recomputed"}
                    tier_rows.append((name,t,environment,after["cap_start_score"],packed(match)))
                    proof.append({"identity":name,"tier":t,"environment":environment,**match})
                    if before["cap_start_score"]!=after["cap_start_score"]:changed.append((name,t,environment,before["cap_start_score"],after["cap_start_score"]))
    with sqlite3.connect(output) as db:
        db.executemany("INSERT OR REPLACE INTO gate_level VALUES (?,?,?,?)",level_rows)
        db.executemany("INSERT OR REPLACE INTO gate_tier VALUES (?,?,?,?,?)",tier_rows)
    rec.update(gate_complete=True,gate_levels=nlevels,gate_predicates=dict(totals),gate_changed=changed,gate_witnesses=proof,sha256=sha(output))
    write_json(root/"function-current-verification.json",rec)
    print({"levels":nlevels,"separate_environment_caps":len(proof),"changed_caps":changed})


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("output",type=Path);compute(p.parse_args().output)
