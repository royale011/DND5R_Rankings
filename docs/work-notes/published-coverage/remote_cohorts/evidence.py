"""Export the fixed controls and their hashes without shipping local prices or machine addresses."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]


def read(path):
    return json.loads(path.read_bytes())


def public_reference(value):
    return {k:v for k,v in value.items() if k!="native"}


def record(source):
    linux=read(source/"linux-control.json")
    for value in linux["results"].values():
        value.pop("payload",None)
    med=read(source/"flow-warm.json")
    alone=read(source/"reference-warm.json")
    if med["answer"]!=alone["sha256"]:raise ValueError("warm control mismatch")
    small=read(source/"pilot-paid/receipt.json")
    small["reference"]=public_reference(small["reference"])
    heavy=[]
    work=source/"production"
    qual=read(work/"qualifications.json")
    for h in qual["cards"]:
        folder=work/"cards"/h
        row=read(folder/"receipt.json")
        row["reference"]=public_reference(row["reference"])
        row["commit"]=read(folder/"commit.json")
        heavy.append(row)
    winseed={}
    for name in ("fighter10","bard10","paladin20-aoe"):
        winseed[name]={}
        for short in ("312","314"):
            for seed in ("1","998"):
                path=source/name/f"isolated-{short}-{seed}.json"
                if path.is_file():
                    info=read(path)
                    if info["answer"]!=linux["results"][name]["trace"]["answer"]:
                        raise ValueError("signed controls disagree across CPython or hash-seed")
                    winseed[name][short+"/"+seed]={k:info[k] for k in ("cpu","wall","answer","unique")}
    return {"scope":"普通官方完整资源；不改变规则、伤害抽样和档线","linux_fixed_controls":linux,
            "windows_version_and_hash_seeds":winseed,"streaming_warm":med,"local_cpp_warm":public_reference(alone),
            "cold_pilot":small,"heavy":heavy,"integrity_controls":read(source/"controls-commit-1/checks.json"),
            "null_parent":read(source/"paladin20/null.json"),"worker_qualification":qual}


def production_record(source,index):
    work=source/"production"
    rates=Counter()
    measurements=Counter()
    levels=Counter()
    paid=Counter()
    spot=Counter()
    cards=[f.parent for f in sorted((work/"cards").glob("*/commit.json"))]+[source/"pilot-paid"]
    for folder in cards:
        row=read(folder/"receipt.json")
        action=read(folder/"commit.json")
        r=row["remote"]
        levels[str(row["key"]["lv"])]+=1
        rates["new_measured"]+=action["new_measured"]
        rates["new_party_proofs"]+=action["new_policy"]
        rates["new_canonical_physical_rows"]+=action["new_physical"]
        rates["card_distinct_price_requests"]+=r["queried"]
        rates["forwarded_physical_events"]+=r.get("returned_physical_events",r.get("guarded",0))
        rates["whole_reference_comparisons"]+=int(row["absolute_equal"] is True)
        measurements["host_price_cpu_s_on_successful_attempts"]+=r["host_cpu"]
        measurements["worker_cpu_s_on_successful_attempts"]+=r["worker"]["cpu"]
        if row["absolute_equal"]:
            measurements["matched_reference_cpu_s"]+=row["reference"]["cpu"]
            measurements["matched_worker_cpu_s"]+=r["worker"]["cpu"]
        paid.update(row["paid"])
        spot.update(row.get("independently_checked_this_attempt",{}) if row.get("physical_check_stride",1)>1 else row["paid"])
    admission=read(work/"final-admission.json")
    if set(admission["missing"])!={str(n) for n in range(10,19)} or any(admission["missing"].values()):
        raise ValueError("a retained high-cost card remains")
    with gzip.open(index,"rt",encoding="utf-8-sig",newline="") as fp:
        import csv
        by_hash=[r["正式物理菜单键"] for r in csv.DictReader(fp)]
    if len(by_hash)!=len(cards) or len(set(by_hash))!=len(cards):
        raise ValueError("the public index does not cover each staged key exactly once")
    work_hashes={read(f/"receipt.json")["key"]["hash"] for f in cards}
    if set(by_hash)!=work_hashes:
        raise ValueError("public index contains another staged card")
    return {"verified_source_rows":len(cards),"levels":dict(sorted(levels.items(),key=lambda p:int(p[0]))),
            "actual":dict(rates),"new_prices_by_trials":dict(paid),"independent_dice_comparisons_by_trials":dict(spot),
            "observed_cpu_seconds":dict(measurements),"admission_recheck":admission,
            "index_sha256":hashlib.sha256(index.read_bytes()).hexdigest(),"index_bytes":index.stat().st_size}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("scratch",type=Path)
    p.add_argument("--out",type=Path,default=HERE/"controls.json")
    p.add_argument("--production-index",type=Path)
    a=p.parse_args()
    result=production_record(a.scratch,a.production_index) if a.production_index else record(a.scratch)
    data=(json.dumps(result,ensure_ascii=False,indent=2)+"\n").encode()
    a.out.write_bytes(data)
    print(len(data),hashlib.sha256(data).hexdigest())
