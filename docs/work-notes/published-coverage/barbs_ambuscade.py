"""Join the corrected 2015 Ambuscade to the SCC switch on just four existing source identities."""
from pathlib import Path
import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from barbs_inputs import WORK, packed, save
from barbs_run import snapshot
from library import TMP, write_bytes
import subprocess
import time

KEYS=("base:Ranger (Ambuscade)/UARanger","Ranger (Ambuscade)/Guardian/UARanger",
      "Ranger (Ambuscade)/Seeker/UARanger","Ranger (Ambuscade)/Stalker/UARanger")
STUDY="ambuscade-confirmation"


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def job(lv,rev,source,dayroot,fieldroot): 
    root=TMP/"parity/production"
    di=range(0,5) if lv<5 else range(5,10)
    prior=packed(WORK/"policies/final-production/standard"/f"level-{lv}.json.gz")
    old={}
    choices={}
    keys=("Ref","Bard",*KEYS)
    old["days"]=[{k:v for k,v in records.items() if k.rsplit("|",2)[0] in keys} for records in prior["days"]]
    old["fields"]={k:v for k,v in prior["fields"].items() if k.rsplit("|",3)[0] in keys}
    old.update(weights={},subjects=list(keys),anchor="legacy",daySeeds=[870251,431887],seeds=[1512201,8804107],sample=512)
    save(WORK/"policies/ambuscade/standard"/f"level-{lv}.json.gz",old)
    regular=packed(WORK/"policies-on/final-production/standard"/f"level-{lv}.json.gz")
    choices["days"]=[];hashes={}
    for j in (0,1):
        f=dayroot/f"day{j}"/f"level-{lv}.json.gz";obs=packed(f);hashes["day"+str(j)]=sha(f)
        assert obs["n"]==512 and obs["seed"]==(870251,431887)[j]
        src={f"{r['key']}|{r['day']}|{r['shell']}":[r["policy"],"original",r["means"][:6]] for r in obs["rows"] if r["day"] in di}
        out={}
        for who in keys:
            for day in di:
                for seat in (0,1):
                    key=f"{who}|{day}|{seat}"
                    if who not in KEYS:
                        out[key]=regular["days"][j][key]
                        if key in src and (src[key][0]!=out[key][0] or max(abs(a-b) for a,b in zip(src[key][2],out[key][2]))>2e-10):
                            raise ValueError(("不受影响的固定对照不一致",lv,key))
                    else:out[key]=src[key]
        choices["days"].append(out)
    fields={k:v for k,v in regular["fields"].items() if k.rsplit("|",3)[0] in keys}
    f=fieldroot/"field0"/f"level-{lv}.json.gz"
    if f.is_file():
        inp=packed(f);assert inp["n"]==512 and inp["seeds"]==[1512201,8804107]
        for row in inp["data"]:
            who,_,i,c,h,pol,x,y=row[:8];k=f"{who}|{i}|{c}|{h}"
            if who in KEYS:fields[k]=[pol,x,y]
            elif who in keys and k in fields and max(abs(x-fields[k][1]),abs(y-fields[k][2]))>2e-10:
                raise ValueError(("无开场能力的岗位对照不同",lv,k))
        hashes["field0"]=sha(f)
    else:raise ValueError(("需具名现场原值或已签相等窗口",f))
    choices.update(fields=fields,weights={},subjects=list(keys),sample=512,daySeeds=[870251,431887],seeds=[1512201,8804107],
                   anchor="on",onEngine=source,sourceHashes=hashes)
    dest=WORK/"policies-on/ambuscade/standard"/f"level-{lv}.json.gz";save(dest,choices)
    n=512;out=WORK/"batches"/rev/"ambuscade/standard"/f"level-{lv}-0-{n}.json.gz"
    receipt=out.with_suffix(".receipt.json")
    inputs=dict(engine=rev,sourceEngine=source,group="ambuscade",region="standard",level=lv,n=n,start=0,absolute=False,anchor="on",
                screen=0,field_screen=0,policies=sha(dest),world=sha(root/"world.json.gz"),input=sha(root/f"level-{lv}.json.gz"))
    if receipt.is_file() and out.is_file():
        old=json.loads(receipt.read_text("utf8"))
        if old["inputs"]==inputs and old["output"]==sha(out):return
    subprocess.run(["node",str(WORK/"engines"/rev/"published-coverage/barbs_runner.mjs"),"root="+str(TMP),"work="+str(WORK),
        "group=ambuscade","region=standard",f"lv={lv}","n=512","start=0","rev="+rev,"absolute=0","input="+str(root),"anchored=on"],check=True)
    raw=packed(out);assert len({r[0] for r in raw["days"]})==len(keys)
    for row in raw["fields"]:
        if row[0] in KEYS and any(row[i] for i in (5,6,7)):raise ValueError(("无银光的单人岗位出现调用或差分",lv,row[:8]))
    write_bytes(receipt,json.dumps({"inputs":inputs,"output":sha(out),"paired":raw["simulated"],"exact_equal":raw["skipped"]}).encode())


def run(engine,dayroot,fieldroot,source,workers):
    if sha(engine.parent/"engine.json")!=source:raise ValueError("游侠补片的源清单签名不符合声明")
    frozen=json.loads((engine.parent/"engine.json").read_text("utf8"))
    for name,h in frozen.items():
        path=(engine/name).resolve()
        if not path.is_relative_to(engine.resolve()) or sha(path)!=h:raise ValueError(("开场动作源有变",name))
    for file in ("world.json.gz",*(f"level-{l}.json.gz" for l in range(1,6))):
        if sha(engine.parent/file)!=sha(TMP/"parity/production"/file):raise ValueError(("开场使用不同的角色或世界",file))
    rev=snapshot(engine);plan=[("ambuscade","standard",l,512) for l in range(1,6)]
    record=WORK/(STUDY+"-plan.json");write_bytes(record,json.dumps({"revision":rev,"anchor":"on","jobs":plan,"sourceEngine":source}).encode())
    def dispatch(l):
        required=[WORK/"policies-on/final-production/standard"/f"level-{l}.json.gz",fieldroot/"field0"/f"level-{l}.json.gz",
                  *(dayroot/f"day{j}"/f"level-{l}.json.gz" for j in range(2))]
        while not all(p.is_file() for p in required):time.sleep(30)
        job(l,rev,source,dayroot,fieldroot)
    with ThreadPoolExecutor(workers) as pool:list(pool.map(dispatch,range(1,6)))
    write_bytes(WORK/(STUDY+"-complete.json"),json.dumps({"revision":rev,"count":5,"plan":sha(record)}).encode())
    from barbs_pack import run as pack
    pack(STUDY,"ambuscade")
    print("游侠开场与银光联合补片",rev,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--engine",type=Path,required=True);p.add_argument("--days",type=Path,required=True)
    p.add_argument("--fields",type=Path,required=True);p.add_argument("--source",required=True);p.add_argument("--workers",type=int,default=2)
    a=p.parse_args();run(a.engine,a.days,a.fields,a.source,a.workers)
