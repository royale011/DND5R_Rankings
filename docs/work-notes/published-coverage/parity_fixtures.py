"""Preserve the actual departure cards, common event runtime and receipts of the expanded review."""
import argparse
import gzip
import hashlib
import json
import os
import tempfile
import zipfile
from pathlib import Path

from archive_inputs import encode, member, render
from library import HERE,TMP,write,write_bytes
from run_trial import digest
from parity_inputs import WORK
from parity_obligations import expected as expected_jobs

GROUPS=("production","shelves","selective")
SEEDS_DAY=(870251,431887)


def make_inputs(root,folder,require_jobs=True):
    folder=folder.resolve();folder.mkdir(parents=True,exist_ok=True)
    manifest={"worlds":{},"targets":{},"levels":{},"engine":{}}
    budget=[];written=set()
    with tempfile.NamedTemporaryFile(dir=folder,delete=False) as f:pending=Path(f.name)
    try:
        with zipfile.ZipFile(pending,"w") as out:
            for kind,filename in (("worlds","world.json.gz"),("targets","targets.json")):
                for group in GROUPS:
                    p=root/group/filename;h=digest(p);manifest[kind][group]=h
                    if h not in written:member(out,"bytes/"+h,p.read_bytes());written.add(h)
            for lv in range(1,21):
                seen={};pool=[];layers={}
                for group in GROUPS:
                    path=root/group/f"level-{lv}.json.gz"
                    raw=path.read_bytes();plain=gzip.decompress(raw);doc=json.loads(plain)
                    idx=[]
                    for profile in doc["profiles"]:
                        b=encode(profile)
                        i=seen.get(b)
                        if i is None:i=len(pool);seen[b]=i;pool.append(b)
                        idx.append(i)
                    doc["profiles"]=idx
                    if render(doc,pool)!=plain:raise ValueError(("non-reproducible archive encoding",group,lv))
                    layers[group]={"layout":doc,"header":raw[:10].hex(),"sha256":hashlib.sha256(raw).hexdigest()}
                member(out,f"levels/{lv}/cards.jsonl",b"\n".join(pool))
                member(out,f"levels/{lv}/groups.json",encode(layers))
                manifest["levels"][str(lv)]={g:s["sha256"] for g,s in layers.items()}
            if require_jobs:
                for group in GROUPS:
                    base=root/group/"batches/complete";params=json.loads((base/"engine.json").read_text("utf8"))
                    engine=hashlib.sha256(json.dumps(params,sort_keys=True).encode()).hexdigest()[:18]
                    manifest["engine"][group]=engine
                    for rel,expected in params.items():
                        src=root/"engines"/engine/rel
                        if digest(src)!=expected:raise ValueError(("engine file",group,rel))
                        if expected not in written:member(out,"bytes/"+expected,src.read_bytes());written.add(expected)
                    if "manifest/"+engine not in written:
                        member(out,"manifest/"+engine,encode(params));written.add("manifest/"+engine)
                    receipts=list(base.glob("*/*/level-*.receipt.json"))
                    if not receipts:raise ValueError(("empty production run",group))
                    cells=set();directories=set()
                    for receipt in receipts:
                        record=json.loads(receipt.read_text("utf8"));job=record["job"];lv=job["tierLevel"]
                        result=receipt.with_name(receipt.name.replace(".receipt.json",".json.gz"))
                        if (job["input"]!=manifest["levels"][str(lv)][group] or job["engine"]!=engine or
                                job["world"]!=manifest["worlds"][group] or digest(result)!=record["result"]):
                            raise ValueError(("stale execution receipt",group,receipt))
                        expected_n=1024 if job["task"]=="harm" else 512
                        if job["n"]!=expected_n or job["screen"]!=48 or job.get("barbsMode")!="on":
                            raise ValueError(("different central approximation",receipt))
                        coord=job["setting"],lv,job["task"],job["seed"]
                        if coord in cells:raise ValueError(("duplicate paid task",coord))
                        cells.add(coord)
                        directories.add((job["setting"],receipt.parent.name,lv))
                        budget.append((group,job["setting"],lv,job["task"],job["n"],job["screen"],job["seed"],
                                       len(job["keys"]),engine,job["input"],job["world"],record["result"]))
                    days={("standard",lv,"day",seed) for lv in range(1,21) for seed in SEEDS_DAY}
                    fields={("standard",lv,"field",1512201) for lv in range(1,21)}
                    harm={("standard",lv,"harm",seed) for lv in range(1,21) for seed in (1639701,6757021)} if group!="selective" else set()
                    if not (days|fields|harm)<=cells:raise ValueError(("missing standard study",group))
                    if directories!=expected_jobs(root,group):raise ValueError(("missing settings or repetitions",group,expected_jobs(root,group)-directories))
                if len(set(manifest["engine"].values()))!=1:
                    raise ValueError(("mixture of on-rules in the three study populations",manifest["engine"]))
            member(out,"manifest.json",encode(manifest))
        verified=verify(pending)
        os.replace(pending,folder/"parity-measurement-fixtures.zip")
    finally:
        pending.unlink(missing_ok=True)
    if require_jobs:
        write(folder/"parity-sampling.csv.gz",["人物组","环境","等级","任务","确认样本","预选样本","种子","身份数","事件版本","人物输入SHA","世界输入SHA","结果SHA"],sorted(budget))
    print(verified,"recoverable fresh participant levels;",len(budget),"verified event batches",flush=True)


def verify(path,destination=None):
    def restore(rel,raw):
        if destination is None:return
        target=(destination/rel).resolve()
        target.relative_to(destination.resolve())
        if target.is_file() and target.read_bytes()!=raw:raise ValueError(("different existing input",target))
        target.parent.mkdir(parents=True,exist_ok=True)
        write_bytes(target,raw)
    with zipfile.ZipFile(path) as z:
        manifest=json.loads(z.read("manifest.json"))
        for kind in ("worlds","targets"):
            for h in set(manifest[kind].values()):
                if hashlib.sha256(z.read("bytes/"+h)).hexdigest()!=h:raise ValueError(("archived fixed data",h))
            for group,h in manifest[kind].items():
                restore(Path(group)/("world.json.gz" if kind=="worlds" else "targets.json"),z.read("bytes/"+h))
        for engine in set(manifest["engine"].values()):
            files=json.loads(z.read("manifest/"+engine))
            if hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest()[:18]!=engine:
                raise ValueError(("archived engine",engine))
            for h in set(files.values()):
                if hashlib.sha256(z.read("bytes/"+h)).hexdigest()!=h:raise ValueError(("archived rule",h))
            for rel,h in files.items():restore(Path("engines")/engine/rel,z.read("bytes/"+h))
            restore(Path("manifests")/(engine+".json"),json.dumps(files,ensure_ascii=False,indent=2,sort_keys=True).encode())
        n=0
        for label,hashes in manifest["levels"].items():
            pool=z.read(f"levels/{label}/cards.jsonl").splitlines();layers=json.loads(z.read(f"levels/{label}/groups.json"))
            for group,info in layers.items():
                body=render(info["layout"],pool)
                raw=bytes.fromhex(info["header"])+gzip.compress(body,compresslevel=3,mtime=0)[10:]
                if hashlib.sha256(raw).hexdigest()!=hashes[group]:raise ValueError(("character restoration",group,label))
                restore(Path(group)/f"level-{label}.json.gz",raw)
                n+=1
        if n!=20*len(GROUPS):raise ValueError(("missing legal-level participant sets",n))
        return n


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("action",choices=("freeze","verify","restore"))
    p.add_argument("--root",type=Path,default=WORK);p.add_argument("--output",type=Path,default=WORK/"results")
    a=p.parse_args()
    if a.action=="freeze":make_inputs(a.root,a.output)
    else:print(verify(a.output/"parity-measurement-fixtures.zip",a.root if a.action=="restore" else None))
