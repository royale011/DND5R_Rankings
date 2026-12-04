"""Freeze the actual cards, both teams' preselected tactics, and eligible scenario/level jobs."""
import gzip
import hashlib
import json
import shutil

from library import TMP, write, write_bytes
from official_func_policy import engine_inputs
from official_paid_run import SUFFIX
from official_paid_apply import alternate, index as paid_index, share
from official_func_summary import CACHE, measured
from official_func_nova_ablation import read as packed

WORK=TMP/"barbs"


def save(path, obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    write_bytes(path,gzip.compress(json.dumps(obj,ensure_ascii=False,separators=(",",":")).encode(),mtime=0))


def append(dest, other, subset):
    offset=len(dest["profiles"])
    dest["profiles"].extend(other["profiles"])
    for k in subset:
        dest["families"][k]=[[[[[v+offset for v in group],w] for group,w in weights] for weights in stocks]
                            for stocks in other["families"][k]]


def official(lv):
    target=WORK/"inputs/official";target.mkdir(parents=True,exist_ok=True)
    primary=CACHE/"revisions"/(CACHE/"revision.txt").read_text().strip()
    paid=CACHE/"paid-official"/json.loads((CACHE/"paid-official.json").read_text())["revision"]
    data=engine_inputs(lv);base=packed(paid/"original"/f"level-{lv}.json.gz")
    roster,modes=paid_index(paid)
    append(data,base,[k for k in base["families"] if k.endswith(SUFFIX)])
    save(target/f"level-{lv}.json.gz",data)
    if lv==1:shutil.copyfile(CACHE/"world.json.gz",target/"world.json.gz")
    policies=[]
    for j,stage in enumerate(("measured","repeat")):
        rows=measured(primary,stage,lv,with_purchases=False)["rows"]
        out={}
        for r in rows:
            k,di,s=r["key"],r["day"],r["shell"]
            if di>=20:continue
            out[f"{k}|{di}|{s}"]=[r["policy"],r.get("spellPlan","original"),r["means"][:6]]
            if k in roster:
                mode=modes[k+"|L"+str(lv)];alt=alternate(paid,mode,stage,lv)[k+SUFFIX,di,s]
                out[f"{k+SUFFIX}|{di}|{s}"]=[alt["policy"],mode,alt["means"][:6]]
        policies.append(out)
    fields={}
    values=measured(primary,"field",lv,with_purchases=False)["data"]
    alternatives=alternate(paid,"original","field",lv)
    for k,l,i,c,hold,policy,x,y in values:
        fields[f"{k}|{i}|{c}|{hold}"]=[policy,x,y]
        if k in roster:
            a=alternatives[k+SUFFIX,l,i,c,hold];fields[f"{k+SUFFIX}|{i}|{c}|{hold}"]=a[5:8]
    folder=WORK/"policies/official/standard"
    save(folder/f"level-{lv}.json.gz",{"days":policies,"fields":fields,"weights":{k:share(k,paid) for k in roster},
                                     "subjects":list(data["families"])})
    return [("official","standard",lv,len(data["families"]))]


def published(group,lv,*,root=None,label="complete",anchor="legacy",regions=()):
    root=root or TMP/group
    result=[]
    for folder in (root/"batches"/label).iterdir():
        if not folder.is_dir() or not (folder/"day0"/f"level-{lv}.json.gz").exists():continue
        if regions and folder.name not in regions:continue
        if not all((folder/n/f"level-{lv}.json.gz").is_file() for n in ("day0","day1","field0")):continue
        codes={n:hashlib.sha256((folder/n/f"level-{lv}.json.gz").read_bytes()).hexdigest() for n in ("day0","day1","field0")}
        on_engine=None
        if anchor=="on":
            receipts=[folder/n/f"level-{lv}.receipt.json" for n in ("day0","day1","field0")]
            if not all(p.is_file() for p in receipts):continue
            data_sha=hashlib.sha256((root/f"level-{lv}.json.gz").read_bytes()).hexdigest()
            world_sha=hashlib.sha256((root/"world.json.gz").read_bytes()).hexdigest()
            for path,task in zip(receipts,codes):
                signed=json.loads(path.read_text("utf8"));job=signed["job"]
                if signed["result"]!=codes[task] or (job["input"],job["world"],job["tierLevel"],job["setting"])!=(data_sha,world_sha,lv,folder.name):
                    raise ValueError(("正式开术任务与来源不匹配",path))
                if job.get("barbsMode","on")!="on":raise ValueError(("收到其他银光模式",path))
                on_engine=on_engine or job["engine"]
                if job["engine"]!=on_engine:raise ValueError(("同一等级环境包混用引擎",path))
        days=[];seeds=[]
        for s in range(2):
            d=packed(folder/f"day{s}"/f"level-{lv}.json.gz")
            seeds.append(d["seed"])
            days.append({f"{r['key']}|{r['day']}|{r['shell']}":[r["policy"],"original",r["means"][:6]] for r in d["rows"] if r["day"]<20})
        d=packed(folder/"field0"/f"level-{lv}.json.gz")
        fields={f"{k}|{i}|{c}|{hold}":[pol,x,y] for k,l,i,c,hold,pol,x,y in d["data"]}
        keys=sorted({k.rsplit("|",3)[0] for k in fields})
        save(WORK/("policies-on" if anchor=="on" else "policies")/group/folder.name/f"level-{lv}.json.gz",
             {"days":days,"fields":fields,"weights":{},"subjects":keys,"anchor":anchor,
              "source":str(folder),"sample":d["n"],"seeds":d["seeds"],"daySeeds":seeds,
              "sourceHashes":codes,"onEngine":on_engine})
        result.append((group,folder.name,lv,len(keys)))
    return result


def run():
    jobs=[]
    for lv in range(1,21):
        for g in ("final-production","final-shelves"):
            jobs.extend(published(g,lv))
        jobs.extend(official(lv))
        print("配对人物/策略",lv,flush=True)
    write("barbs-batches.csv",["输入组","环境","等级","含对照身份数"],jobs)
    write_bytes(WORK/"jobs.json",json.dumps(jobs,ensure_ascii=False).encode())


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--annotate-official",action="store_true")
    parser.add_argument("--on-batch")
    args=parser.parse_args()
    if args.annotate_official:
        from parity_inputs import assemble
        src=WORK/"inputs/official";dest=WORK/"inputs-annotated/official";dest.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src/"world.json.gz",dest/"world.json.gz")
        for lv in range(1,21):
            data=packed(src/f"level-{lv}.json.gz")
            save(dest/f"level-{lv}.json.gz",assemble(data,data,()))
            print("共用资格与SCC名额",lv,flush=True)
    elif args.on_batch:
        verified=[]
        for group in ("final-production","final-shelves"):
            for lv in range(1,21):
                verified.extend(published(group,lv,root=TMP/"parity"/group.removeprefix("final-"),label=args.on_batch,anchor="on"))
        print("取得正式on源",len(verified),"等级环境包",flush=True)
    else:run()
