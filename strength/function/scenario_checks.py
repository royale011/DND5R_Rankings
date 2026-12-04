"""Reproducible same-party probes for paid training, spell range and consecutive adventure days."""
import argparse
import hashlib
from pathlib import Path
from .core import packed,CORE
from .replay import options,envelope,packet,execute
from .rules import SCC
from .store import FunctionStore
from strength.storage import write_json


def run(stage):
    with FunctionStore(stage) as store:
        key="base:Warlord/KT-CLL";lv=12
        custom={"policy":{"banner_catalog":"all"},"resources":[{"op":"modify","id":SCC,"parameters":{"range_ft":30}},
            {"op":"add","id":"project:paid-field-medicine","definition":{"type":"trained_skill","skill":"Medicine",
             "eligibility":{"classes":["Warlord"],"min_level":5},"payment":{"type":"replace_skill","skill":"Perception"}}}]}
        cases={}
        for task in ("field.1.1","day.10","control.6.0"):
            q=store.replay(custom,identity=key,level=lv,task_id=task,samples=64,screen=16,trace_samples=2,trace_limit=130)
            if q["status"]!="complete":raise ValueError(("two interacting changes must share a task execution",task,q["missing"]))
            cert={"outcomes":q["outcomes"],"distinct_state_steps":len(q["transitions"]),"ledger_sha256":hashlib.sha256(packed(q["transitions"]).encode()).hexdigest()}
            for arm in ("before","after"):
                label,p=packet(store,key,lv,"standard","mixed",options(envelope(custom)),task="day.10" if task.startswith("control.") else task,variant=arm)
                cert[arm]={"scc_range_ft":p["barbsRange"],"candidate_profiles":len({x for stock in p["families"]["candidate"] for bin_ in stock for indices,w in bin_ if w>0 for x in indices}),
                           "medicine_training_profiles":sum("Medicine" in a.get("trained",()) for a in p["profiles"]),
                           "perception_training_profiles":sum("Perception" in a.get("trained",()) for a in p["profiles"]),
                           "source_sha":hashlib.sha256(packed(p).encode()).hexdigest()}
            cases[task]=cert
        resequences={}
        for sequence,rest in (([10,11],"none"),([11,10],"none"),([10,11],"short"),([10,11],"long")):
            opt=options(envelope({"scenes":[{"op":"order","id":"known_days","parameters":{"days":sequence,"carry":True}}]}))
            if rest!="none":opt["rest"]["between"]=rest
            typ,p=packet(store,key,lv,"standard","bard",opt,task=f"day.{sequence[0]}",samples=48,screen=16,trace_samples=1,trace_limit=3000)
            q=execute(store,(typ,p))
            records={}
            for seat,result in q["seats"].items():
                trace=result["traces"][0];end=[z for z in trace if z["kind"]=="outcome" and z["action"]=="finish scenario"]
                if len(end)!=2:raise ValueError(("two genuine day-end states required",sequence,seat,len(end)))
                records[seat]={"adventure_days":[x["target"] for x in end],"initial_and_final":[[x["before"],x["after"]] for x in end],
                               "means":result["mean"],"policy":result["policy"],"confirmation_seed":q["seed"]}
            resequences[f"{sequence[0]}/{sequence[1]}/{rest}"]=records
        result={"joint_typed_changes":custom,"combination":cases,"same_paid_roster_and_real_stock":resequences,
                "scope":"conditional replay controls; only certified extensive samples enter the published center"}
    write_json(Path(stage)/"function-scenario-controls.json",result)
    print({"joint":list(cases),"ordered_days_and_rest":list(resequences)})


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("stage",type=Path);run(p.parse_args().stage)
