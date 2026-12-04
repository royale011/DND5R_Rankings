"""Pair each previously scoped local damage scene with its generic twin using the updated engine."""
import argparse
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from library import HERE, TMP, read, write, write_bytes
from parity_inputs import WORK
from parity_obligations import source_manifest
from run_trial import snapshot, digest
from setting_damage import compact_cards, obj, dump, SEEDS
import setting_damage_results as results


def prepare(root, destination, levels, version=None):
    old=TMP/"setting-damage"
    site=root/"setting-damage"
    site.mkdir(parents=True,exist_ok=True)
    destination.mkdir(parents=True,exist_ok=True)
    for name in ("roster.json","panels.json"):
        write_bytes(site/name,(old/name).read_bytes())
    runner=(HERE/"setting_damage.mjs").read_text("utf8")
    location="const tmp=path.resolve(here,'../../../tmp/published-coverage');"
    assert runner.count(location)==1
    sunlight="""     if(index<4&&state.directSunlight&&d.party[index].p.cls==='Kindred'&&!d.party[index].dead){
        const actor=d.party[index];actor.hit(5,d.rd[index]);
     }"""
    assert runner.count(sunlight)==1
    # The common beginTurn now pays the printed radiant damage using
    # day.publicSite, including vulnerability and the actually selected feat.
    runner=runner.replace(sunlight,"")
    write_bytes(site/"runner.mjs",runner.replace(location,"const tmp=path.resolve(here,'..');").encode("utf8"))
    if version:
        engine=version;engine_path=root/"engines"/engine
        manifest=obj(root/"manifests"/(engine+".json"))
        import hashlib
        if hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()[:18]!=engine:raise ValueError("regional engine manifest")
    else:
        engine,engine_path,manifest=snapshot(root)
    write_bytes(site/"runtime-manifest.json",json.dumps(manifest,sort_keys=True).encode())
    for name,expected in manifest.items():
        path=site/"runtime"/name;path.parent.mkdir(parents=True,exist_ok=True)
        write_bytes(path,(engine_path/name).read_bytes())
        if digest(path)!=expected:raise ValueError(("regional engine",name))
    roster=obj(site/"roster.json")
    records=[]
    for lv in levels:
        wanted=set().union(*(set(v) for k,v in roster.items() if k.startswith(f"{lv}/")))
        groups={};assigned=set()
        for group in ("production","shelves"):
            path=root/group/f"level-{lv}.json.gz"
            names=(wanted-assigned)&set(obj(path)["families"])
            if not names:continue
            groups[group]=compact_cards(path,names);assigned.update(names)
            records.extend((lv,k,group,digest(path)) for k in sorted(names))
        if assigned!=wanted:raise ValueError(("unmeasured regional card",lv,wanted-assigned))
        dump(site/f"cards-{lv}.json.gz",groups)
    write(destination/"regional-inputs.csv",["等级","身份","书架人物组","人物表SHA256"],records)
    print(f"{engine}; {len(records)} paired regional level seats",flush=True)


def measure(root, levels, jobs, samples):
    site=root/"setting-damage";runner=site/"runner.mjs"
    results.WORK=site;results.RUNNER=runner
    (site/"samples").mkdir(exist_ok=True)
    def one(lv):
        f=site/"samples"/f"level-{lv}.json.gz"
        receipt=site/"samples"/f"level-{lv}.receipt.json"
        deps=[digest(site/"runtime-manifest.json"),*(digest(root/group/"world.json.gz") for group in ("production","shelves"))]
        if f.exists() and receipt.exists():
            r=obj(f)
            if obj(receipt)==[deps,digest(f)] and (r["n"],r["seeds"],r["runner"],r["stamp"])==(samples,list(SEEDS),digest(runner),results.stamp(lv)):
                return
        subprocess.run(["node",str(runner),str(lv),str(samples),*(str(s) for s in SEEDS)],check=True,
                       env={**os.environ,"DND5R_BARBS":"on"})
        dump(receipt,[deps,digest(f)])
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        list(pool.map(one,levels))


def publish(root,destination,levels,manifests=()):
    destination=destination.resolve()
    destination.mkdir(parents=True,exist_ok=True)
    results.WORK=root/"setting-damage";results.RUNNER=results.WORK/"runner.mjs"
    for lv in levels:
        path=results.WORK/"samples"/f"level-{lv}.json.gz"
        deps=[digest(results.WORK/"runtime-manifest.json"),*(digest(root/group/"world.json.gz") for group in ("production","shelves"))]
        if obj(path.with_name(f"level-{lv}.receipt.json"))!=[deps,digest(path)]:raise ValueError(("regional branch receipt",lv))
    from parity_regional_overlays import bind
    resolve,complete=bind(manifests,destination)
    raw,bridges,bins=results.aggregate(levels,resolve)
    complete(levels)
    names=("setting-damage-raw.csv.gz","setting-damage-seat-bridge.csv.gz")
    for name,records in zip(names,(raw,bridges),strict=True):
        first=next(iter(read(HERE/name)))
        write(destination/name,list(first),records)
    from collections import defaultdict
    rates={(r["人物"],int(r["等级"]),r["环境"]):float(r["场景内采用率"]) for r in read(HERE/"setting-shares.csv.gz")}
    seats=defaultdict(lambda:[0.,0.,0.,0.])
    for k,lv,env,w,gm,gb,am,ab,*rest in bridges:
        if "受评" not in rest[-1]:continue
        t=1+sum(lv>=g for g in (5,11,17));share=.05*rates[k.removesuffix(" [关联出版物]"),lv,env]/(8*(4,6,6,4)[t-1])
        totals=seats[k,env,t];totals[0]+=share*(am-gm);totals[1]+=share*(ab-gb)
        totals[2]+=share*(rest[0]+rest[1])/2;totals[3]+=share*(rest[2]+rest[3])/2
    header=list(next(iter(read(HERE/"setting-damage-weighted-deltas.csv"))))
    write(destination/"setting-damage-weighted-deltas.csv",header,
          ((k,env,t,v[0],v[1],(v[0]+v[1])/2,v[2],v[3]) for (k,env,t),v in sorted(seats.items())))
    from statistics import mean
    write(destination/"setting-damage-tier-diagnostic.csv",list(next(iter(read(HERE/"setting-damage-tier-diagnostic.csv")))),
          ((k,env,t,len(v),*map(mean,zip(*v))) for (k,env,t),v in sorted(bins.items())))
    source_rows=list(read(root/"results/regional-inputs.csv"))
    write(destination/"setting-damage-inputs.csv",list(next(iter(read(HERE/"setting-damage-inputs.csv")))),
          ((r["等级"],r["身份"],"parity/"+r["书架人物组"],r["人物表SHA256"]) for r in source_rows))
    signature=[("共同事件清单","runtime-manifest.json",digest(results.WORK/"runtime-manifest.json")),
               ("地方试题","panels.json",digest(results.WORK/"panels.json")),
               ("配对脚本","runner.mjs",digest(results.RUNNER))]
    signature.extend(("双批逐级结果",str(lv),digest(results.WORK/"samples"/f"level-{lv}.json.gz")) for lv in levels)
    write(destination/"setting-damage-execution-signatures.csv",["性质","输入或结果","SHA256或签名"],signature)
    from types import SimpleNamespace
    results.write=lambda name,cols,rows:write(destination/name,cols,rows)
    results.check(SimpleNamespace(levels=levels),(raw,bridges,bins))
    print(len(raw),"regional observation rows;",len(bridges),"eight-window paired receipts",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step",choices=("prepare","measure","publish"))
    parser.add_argument("--root",type=Path,default=WORK)
    parser.add_argument("--destination",type=Path,default=WORK/"results")
    parser.add_argument("--levels",nargs="+",type=int,default=list(range(1,21)))
    parser.add_argument("--jobs",type=int,default=3)
    parser.add_argument("--samples",type=int,default=128)
    parser.add_argument("--engine")
    parser.add_argument("--overlays",nargs="+",type=Path,
                        default=[source_manifest(TMP/k) for k in ("specialist-actions","parity-residual")])
    a=parser.parse_args()
    if a.step=="prepare":prepare(a.root,a.destination,a.levels,a.engine)
    elif a.step=="measure":measure(a.root,a.levels,a.jobs,a.samples)
    else:publish(a.root,a.destination,a.levels,a.overlays)
