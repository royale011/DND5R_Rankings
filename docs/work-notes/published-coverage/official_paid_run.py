"""Reprice only eligible source identities; keep both fixed fourth seats unchanged."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from itertools import product
from pathlib import Path
import gzip,json,os,subprocess,time
from official_func_controls import HERE,ROOT,source,export
from official_func_run import CACHE,snapshot
from official_func_policy import engine_inputs
from official_func_nova_ablation import read,save,characters
from official_paid_choices import SHARES,paid_card,paired_profile
from dpr.resource_matrix.subclasses.catalog import SUPERSEDED
from actor import Subject,available_cards
from gear import PRIMARY
from recon_cards import WINDOWS
from common import tier

SUFFIX="@paid-drops"
ROSTER={k:c for k,c in source.SUBJECTS.items() if k not in SUPERSEDED and c in SHARES}
def assignment(l,basedir):
    data=engine_inputs(l)
    selected=("Ref","Bard",*ROSTER)
    data["families"]={k:data["families"][k] for k in dict.fromkeys(selected)}
    include={i for windows in data["families"].values() for stocks in windows for cs in stocks for ids,_ in cs for i in ids}
    ids=sorted(include);index={old:new for new,old in enumerate(ids)}
    data["profiles"]=[data["profiles"][i] for i in ids]
    for windows in data["families"].values():
        for stocks in windows:
            for cs in stocks:
                for r in cs:r[0]=[index[i] for i in r[0]]
    marker={json.dumps(p,sort_keys=True,separators=(",",":"),ensure_ascii=False):i for i,p in enumerate(data["profiles"])}
    access=[]
    for key,cls in ROSTER.items():
        grouped=[];prior=list(source.variants_of(key,l))
        fraction=sum(w for w,c in prior if paid_card(c) is not c)
        access.append([key,cls,l,SHARES[cls],fraction,SHARES[cls]*fraction,
                       "四级塑能等占位或尚未达级" if fraction<1 else "适格"])
        if not fraction:
            data["families"][key+SUFFIX]=data["families"][key]
            continue
        for window in WINDOWS:
            stocks=[]
            for stock in PRIMARY:
                counts=Counter()
                for w,c in prior:
                    c=replace(c,window=window,stock=stock)
                    options=available_cards(c) if isinstance(c,Subject) else [c]
                    found=[]
                    for v in options:
                        p=paired_profile(v);token=json.dumps(p,sort_keys=True,separators=(",",":"),ensure_ascii=False)
                        if token not in marker:marker[token]=len(data["profiles"]);data["profiles"].append(p)
                        found.append(marker[token])
                    counts[tuple(sorted(set(found)))]+=w
                assert abs(sum(counts.values())-1)<1e-8
                stocks.append([[list(g),w] for g,w in counts.items()])
            grouped.append(stocks)
        data["families"][key+SUFFIX]=grouped
    for mode in ("original","reserve"):
        save(basedir/mode/f"level-{l}.json.gz",data)
    save(basedir/"off"/f"level-{l}.json.gz",characters(data,list(data["families"])))
    return access

def node(exe,folder,lv,name,keys,field=False,policies=None):
    dest=folder/name/f"level-{lv}.json.gz"
    if dest.is_file():return
    args=[f"levels={lv}","n=2048","keys="+"|".join(keys)]
    if field:args.extend(["screen=128","folder="+name])
    else:
        args.extend(["screen=160","train=290117","run="+name,"seed="+str(1208749 if name=="repeat" else 870251)])
        if policies:args.append("policies="+policies)
    subprocess.run(["node",str(exe),*args],env={**os.environ,"DND5R_TRIAL_CACHE":str(folder)},check=True)

def run():
    rev,snap=snapshot();dest=CACHE/"paid-official"/rev
    dest.mkdir(parents=True,exist_ok=True)
    meta=dict(revision=rev,shares=SHARES,subjects=ROSTER,helper="fixed original Bard and Ref")
    (CACHE/"paid-official.json").write_text(json.dumps(meta,indent=2)+"\n","utf8")
    source.cache_properties_once();world=read(CACHE/"world.json.gz")
    for mode in ("original","off","reserve"):
        clone=dict(world);clone["novaMode"]=mode
        if mode=="off":
            clone["spells"]={k:v for k,v in world["spells"].items() if k!="Holy Nova"};clone["clericList"]=[k for k in world["clericList"] if k!="Holy Nova"]
        save(dest/mode/"world.json.gz",clone)
    inputs=[]
    for lv in range(1,21):inputs.extend(assignment(lv,dest))
    export("official-paid-eligibility.csv","身份 本职 等级 项目先验 原成长卡中可替换份额 中心实际份额 资格".split(),inputs)
    # Each paired endpoint has its own physical ability array, subclass features
    # and prior investment. Identical rendered profiles are interned by value.
    engine=snap/"tier-adventure-days"
    all_alts=["Ref","Bard",*(k+SUFFIX for k in ROSTER)]
    def fields(lv):node(engine/"field-trial/roll.mjs",dest/"original",lv,"field",all_alts,True)
    with ThreadPoolExecutor(5) as pool:list(pool.map(fields,range(1,21)))
    policy=json.loads((CACHE/"nova-policy-request.json").read_text("utf8"))
    pol=CACHE/"nova-policy"/policy["revision"]
    while not (pol/"choices.json").is_file():time.sleep(10)
    choices=json.loads((pol/"choices.json").read_text("utf8"))
    active=json.loads((pol/"eligibility.json").read_text("utf8"))
    for lv in range(1,21):
        info=set(active[str(lv)])
        # A paid background cannot add Holy Nova. Below 4 the general feat
        # branch is physically identical to its parent; the known roster still
        # records that exact equality when necessary.
        for k in ROSTER:
            if not info or k not in info|{"Ref","Bard"}:choices[k+"|L"+str(lv)]="original"
            else:choices[k+"|L"+str(lv)]=choices[k+"|"+str(tier(lv))]
    (dest/"modes.json").write_text(json.dumps(choices,indent=2)+"\n","utf8")
    def days(job):
        l,mode=job;ks=[k+SUFFIX for k in ROSTER if choices[k+"|L"+str(l)]==mode]
        if not ks:return
        keys=["Ref","Bard",*ks]
        node(engine/"trial/roll.mjs",dest/mode,l,"measured",keys)
        node(engine/"trial/roll.mjs",dest/mode,l,"repeat",keys,policies="measured")
    with ThreadPoolExecutor(5) as pool:list(pool.map(days,product(range(1,21),("off","reserve","original"))))
    meta["complete"]=True
    (dest/"run.json").write_text(json.dumps(meta,indent=2)+"\n","utf8")
    print("已复核",len(ROSTER),"种官方付费端点",flush=True)
if __name__=="__main__":run()
