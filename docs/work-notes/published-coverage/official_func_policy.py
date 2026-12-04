"""Choose Holy Nova's whole-tier adventuring-day policy on two independent pilots."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from pathlib import Path
import gzip,json,os,subprocess
from statistics import mean
from official_func_run import CACHE,snapshot
from official_func_controls import HERE,export
from official_func_nova_ablation import KEYS,read,save,characters
from official_func_nova_peers import has_route
from common import tier

MODES=("original","off","reserve")
PILOTS=(7102403,6417211)
def engine_inputs(lv):
    data=read(CACHE/f"level-{lv}.json.gz")
    m=json.loads((CACHE/"dunamancy.json").read_text("utf8"));extra=read(CACHE/"schools"/m["revision"]/f"level-{lv}.json.gz")
    offset=len(data["profiles"]);data["profiles"].extend(extra["profiles"])
    for k in m["keys"]:
        fam=extra["families"][k]
        data["families"][k]=[[[[[i+offset for i in opts],w] for opts,w in choices] for choices in stocks] for stocks in fam]
    return data

def may_use(data):
    can={i for i,p in enumerate(data["profiles"]) if has_route(p)}
    own={k for k,fams in data["families"].items() if any(i in can for stocks in fams for rows in stocks for ids,_ in rows for i in ids)}
    return sorted(data["families"] if own&{"Ref","Bard"} else own)

def compact(data,keys):
    data["families"]={k:data["families"][k] for k in keys}
    ids=sorted({i for stocks in data["families"].values() for rs in stocks for cs in rs for opts,_ in cs for i in opts})
    index={x:i for i,x in enumerate(ids)};data["profiles"]=[data["profiles"][i] for i in ids]
    for f in data["families"].values():
        for rs in f:
            for cs in rs:
                for r in cs:r[0]=[index[i] for i in r[0]]
    return data

def setup(dest):
    stages={};world=read(CACHE/"world.json.gz")
    for mode in MODES:
        local=dict(world);local["novaMode"]=mode
        if mode=="off":local["spells"]={k:v for k,v in world["spells"].items() if k!="Holy Nova"};local["clericList"]=[n for n in world["clericList"] if n!="Holy Nova"]
        save(dest/mode/"world.json.gz",local)
    for l in range(1,21):
        data=engine_inputs(l)
        keys=may_use(data);stages[str(l)]=keys
        if not keys:continue
        keys=list(dict.fromkeys(["Ref","Bard",*keys]))
        core=compact(data,keys)
        for mode in ("reserve","original"):save(dest/mode/f"level-{l}.json.gz",core)
        save(dest/"off"/f"level-{l}.json.gz",characters(core,keys))
    (dest/"eligibility.json").write_text(json.dumps(stages,indent=2)+"\n","utf8")
    return stages

def execute(engine,cwd,l,folder,n,seed,keys=None,policies=None):
    path=cwd/folder/f"level-{l}.json.gz"
    if path.is_file():return
    args=[f"levels={l}",f"run={folder}",f"n={n}",f"seed={seed}","screen=160","train=290117"]
    if keys:args.append("keys="+"|".join(keys))
    if policies:args.append("policies="+policies)
    if folder in ("measured","repeat"):args.append("usage=nova")
    subprocess.run(["node",str(engine),*args],check=True,env={**os.environ,"DND5R_TRIAL_CACHE":str(cwd)})

def choose(dest,stages):
    values=defaultdict(lambda:defaultdict(lambda:[[],[]]))
    for lv in range(1,21):
        if not stages[str(lv)]:continue
        for mode in MODES:
            for j in range(2):
                doc=read(dest/mode/f"pilot-{j}"/f"level-{lv}.json.gz")
                assert doc["seed"]==PILOTS[j] and doc["n"]==384
                for row in doc["rows"]:
                    if row["day"]<20:values[row["key"],tier(lv)][mode][j].append(100*row["means"][0])
    all_keys=read(CACHE/"level-20.json.gz")["families"].keys()
    choices={};receipts=[]
    for k in all_keys:
        for t in range(1,5):
            scores=values.get((k,t),{})
            if not scores:chosen="original";means=[[0.,0.]]*3
            else:
                # Same additive constant for all plans for lower levels at
                # which nobody could cast it. Divide by the whole tier.
                total=(4,6,6,4)[t-1]*5*2
                means=[[sum(scores[m][j])/total for j in range(2)] for m in MODES]
                ix=1 # refund a scarce preparation and preserve costly casting if ambiguous
                for q in (2,0):
                    if all(means[q][j]>means[ix][j]+1e-10 for j in (0,1)):ix=q
                chosen=MODES[ix]
            choices[k+"|"+str(t)]=chosen
            receipts.append([k,t,chosen,*[means[m][j]-means[1][j] for m in (0,2) for j in (0,1)]])
    export("official-nova-policy-choices.csv","身份 Tier 预演选定策略 原打法相对撤术预演甲pp 原打法相对撤术预演乙pp 保留资源相对撤术预演甲pp 保留资源相对撤术预演乙pp".split(),receipts)
    (dest/"choices.json").write_text(json.dumps(choices,ensure_ascii=False,indent=2)+"\n","utf8")
    return choices

def run():
    primary=(CACHE/"revision.txt").read_text().strip();rev,snap=snapshot()
    dest=CACHE/"nova-policy"/rev;dest.mkdir(exist_ok=True,parents=True)
    info=dict(primary=primary,revision=rev,pilots=PILOTS,pilot_samples=384,scope="same entire tier and both teams; adventuring days only")
    (CACHE/"nova-policy-request.json").write_text(json.dumps(info,indent=2)+"\n","utf8")
    stages=setup(dest);engine=snap/"tier-adventure-days/trial/roll.mjs"
    def pilot(job):
        lv,mode=job;cwd=dest/mode
        execute(engine,cwd,lv,"pilot-0",384,PILOTS[0])
        execute(engine,cwd,lv,"pilot-1",384,PILOTS[1],policies="pilot-0")
    jobs=[(lv,m) for lv in range(1,21) if stages[str(lv)] for m in MODES]
    with ThreadPoolExecutor(5) as pool:list(pool.map(pilot,jobs))
    selected=choose(dest,stages)
    def confirm(job):
        lv,mode=job
        if mode=="original":return
        active=set(stages[str(lv)])|{"Ref","Bard"}
        keys=[k for k in sorted(active) if selected[k+"|"+str(tier(lv))]==mode or k in KEYS]
        if not keys:return
        cwd=dest/mode
        execute(engine,cwd,lv,"measured",2048,870251,keys,"pilot-0")
        execute(engine,cwd,lv,"repeat",2048,1208749,keys,"pilot-0")
    with ThreadPoolExecutor(5) as pool:list(pool.map(confirm,jobs))
    info["complete"]=True
    (dest/"run.json").write_text(json.dumps(info,indent=2)+"\n","utf8")
    print("五日施法策略独立验证完成",flush=True)
if __name__=="__main__":run()
