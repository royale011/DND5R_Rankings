"""Publish each complete, verified work package as soon as its last upstream receipt exists."""
import argparse
import hashlib
import json
import time
from pathlib import Path
from barbs_results import WORK,HERE,absolute
from barbs_projection import run as project
from barbs_pack import run as pack
from barbs_purchase_results import run as purchases
from barbs_verify_days import compare
from library import write,write_bytes


def verify_base_partitions():
    from barbs_base_priority import absolute as base
    from library import CORE
    keep=set(CORE)|{'Ref','Bard@fixed'};rows=[]
    for lv in range(1,21):
        n=0;largest=0.
        for mode in ('on','off','legacy'):
            complete,fields=absolute('official','standard',lv,mode)
            priority,other_fields=base(lv,mode,final_reactions=True)
            for j,days in enumerate(priority):
                for coord,q in days.items():
                    if coord[0] not in keep:continue
                    v=complete[j][coord];assert q['policy']==v['policy'];n+=len(q['means'])
                    largest=max(largest,*[abs(a-b) for a,b in zip(q['means'],v['means'],strict=True)])
            for coord,vals in other_fields.items():
                if coord[0] in keep:
                    largest=max(largest,*[abs(a-b) for a,b in zip(vals,fields[coord],strict=True)]);n+=2
        if largest>2e-12:raise ValueError(('本职优先分片不等于151人完整数值',lv,largest))
        rows.append((lv,n,largest))
    write('barbs-base-priority-checks.csv',['等级','三态逐项比较数','最大绝对差'],rows)

def finish(tag,engine):
    study={"official":"official-confirmation","published":"published-confirmation","purchases":"purchase-confirmation"}[tag]
    done=WORK/(study+"-complete.json")
    while not done.is_file():time.sleep(45)
    if tag in ("official","published"):
        while not (HERE/f"barbs-{tag}-resolved-run.json").is_file():time.sleep(45)
    if tag=="published":
        while not (HERE/"barbs-ambuscade-run.json").is_file():time.sleep(45)
    meta=json.loads(done.read_text("utf8"))
    plan=json.loads((WORK/(study+"-plan.json")).read_text("utf8"))
    assert meta["revision"]==plan["revision"] and meta["count"]==len(plan["jobs"])
    assert meta["plan"]==hashlib.sha256((WORK/(study+"-plan.json")).read_bytes()).hexdigest()
    if tag=="official":
        verify_base_partitions()
        checks=[r for lv in (1,6) for r in compare(engine,lv,study)]
        write("barbs-normal-entry-checks.csv",["等级","项目","确认批次","同卡同世界比较数","策略分歧","最大绝对误差"],checks)
    repaired=WORK/"published-projection-verified.json"
    if tag=="purchases":purchases(study,"barbs-purchases.csv")
    elif tag=="published" and repaired.is_file():
        audit=json.loads(repaired.read_text("utf8"))
        if audit["study"]!=study or audit["scopes"]!=392 or audit["plan"]!=hashlib.sha256((WORK/(study+"-plan.json")).read_bytes()).hexdigest() or audit["final_endpoints"]!=hashlib.sha256((HERE/"barbs-published-resolved-run.json").read_bytes()).hexdigest():
            raise ValueError("补写表与实际确认名册不一致")
        for filename,digest in audit["files"].items():
            with (HERE/filename).open("rb") as source:
                if hashlib.file_digest(source,"sha256").hexdigest()!=digest:raise ValueError(filename)
    else:project(study,tag,tag=="official")
    pack(study,tag)
    samples=[plan["jobs"][0],plan["jobs"][-1]]
    if tag=="published":samples.append(("final-selective","standard",20,512))
    for g,region,lv,n in samples:
        source_study="selective-confirmation" if g=="final-selective" else study
        for mode in ("archive","legacy","on","off"):
            assert absolute(g,region,lv,mode,source_study)==absolute(g,region,lv,mode,source_study,public=True)
    files=sorted({p.name for p in HERE.glob(f"barbs-{tag}-*") if p.is_file()} |
                 ({"barbs-normal-entry-checks.csv"} if tag=="official" else {"barbs-purchases.csv"} if tag=="purchases" else set()))
    sums={}
    for name in files:
        with (HERE/name).open("rb") as f:sums[name]=hashlib.file_digest(f,"sha256").hexdigest()
    write_bytes(WORK/(tag+"-published.json"),json.dumps({"engine":plan["revision"],"joint":engine.name,"files":sums},
                                                        indent=2,ensure_ascii=False).encode())
    print("独立读回与公开发布完成",tag,meta["count"],flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("tag",choices=("official","published","purchases"))
    parser.add_argument("--engine",type=Path,required=True)
    a=parser.parse_args();finish(a.tag,a.engine)
