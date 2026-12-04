"""把本批职业的正式结果发布到全量表；先核对所有无关身份的行。"""
import argparse,csv,gzip,hashlib,shutil,os,sys,tempfile,json
from pathlib import Path
from elemental_batch import caches,verify,ROOT,OUT
from dpr.resource_matrix.subclasses.report import write_all,regrade_published,save_previous_comparison,save_deployment_comparison
from dpr.resource_matrix.engine import SEED

HERE=Path(__file__).resolve().parent
def read(path):
    with (gzip.open(path,"rt",encoding="utf-8-sig",newline="") if path.suffix==".gz" else path.open(encoding="utf-8-sig",newline="")) as f:
        yield from csv.DictReader(f)

def selected(row):
    return (row.get("身份","").split("/")[0]=="Artificer" or row.get("职业")=="奇械师" or row.get("职业")=="Artificer" or
            row.get("职业／构筑")=="奇械师" or row.get("职业或构筑")=="奇械师")
def tab(path,cols,rows):
    with path.open("w",newline="",encoding="utf-8-sig") as f:
        w=csv.writer(f,lineterminator="\n");w.writerow(cols);w.writerows(rows)

def named_target(stage):
    """元素行动发生于本人回合之后，不改变具名本人峰值的候选骰式。"""
    from collections import Counter
    from dpr.tarrasque_reference import current_levels,render,audit
    old=OUT/"official";folder=stage/"official";levels=current_levels(folder/"levels.csv")
    for name in ("tarrasque-20-routes.csv.gz","tarrasque-melee.csv"):
        shutil.copy2(old/name,folder/name)
    counts=Counter(r["候选类别"] for r in read(folder/"tarrasque-20-routes.csv.gz"))
    rows=list(read(old/"tarrasque-20.csv"))
    for r in rows:r["同级高难参照加权%"]=levels[r["身份"],r["正式分项"]]["查档用未舍入%"]
    tab(folder/"tarrasque-20.csv",list(rows[0]),(list(r.values()) for r in rows))
    (folder/"tarrasque-20.md").write_text(render(rows,counts),encoding="utf-8",newline="\n")
    audit(stage)

def update_ceilings(stage,cache):
    from collections import defaultdict
    from statistics import mean
    from concurrent.futures import ProcessPoolExecutor
    from dpr.resource_matrix.model import CN,TIER_LEVELS
    from dpr.resource_matrix.subclasses.check_ceiling import boundary_candidates,measure_one
    rev={v:k for k,v in CN.items()};sets=defaultdict(list)
    for r in read(stage/"official/tiers.csv"):
        if r["范围"]=="官方子职":sets[int(r["Tier"]),rev[r["分项"]]].append((float(r["查档用未舍入%"]),r["身份"]))
    leaders={}
    for (t,lane),points in sets.items():
        peak=max(v for v,_ in points);family=max(v for (i,l),items in sets.items() if i==t and l.split("_")[1]==lane.split("_")[1] for v,_ in items)
        for v,key in points:
            if v==peak or v>=family-.25 or key=="Fighter/Eldritch Knight/XPHB" and t==4 and lane=="ranged_aoe":leaders[key,t,lane]=v
    boundary=boundary_candidates(sets)
    old={}
    for name in ("ceiling-check.csv","boundary-check.csv"):
        for r in read(OUT/"official"/name):
            k=r["身份"],int(r["Tier"]),rev[r["分项"]];old[k]=r
    pre={}
    if (HERE/"elemental-ceiling-retest.csv").is_file():
        for r in read(HERE/"elemental-ceiling-retest.csv"):
            pre[r["身份"],int(r["Tier"]),rev[r["分项"]]]=float(r["新独立复测%"])
    results={};outstanding=defaultdict(set);allcells={**leaders,**boundary}
    for k,score in allcells.items():
        if k in pre:results[k]=pre[k]
        elif k in old and abs(float(old[k]["主测未舍入%"])-score)<1e-10:results[k]=float(old[k]["独立种子复测%"])
        else:
            key,t,l=k
            for lv in range(TIER_LEVELS[t-1][0],TIER_LEVELS[t-1][1]+1):outstanding[key,lv].add(l)
    if outstanding:
        evidence=cache/"independent-extras";evidence.mkdir(exist_ok=True)
        jobs=[(key,lv,sorted(ls),394221,32768,evidence,evidence) for (key,lv),ls in outstanding.items()]
        readings={}
        with ProcessPoolExecutor(4) as pool:
            for key,lv,data in pool.map(measure_one,jobs):
                readings.update({(key,lv,lane):v for lane,v in data.items()})
        for k in allcells.keys()-results.keys():
            key,t,l=k;lo,hi=TIER_LEVELS[t-1];results[k]=mean(readings[key,i,l] for i in range(lo,hi+1))
    cols="身份 Tier 分项 主测未舍入% 独立种子复测% 差pp 复测种子 复测次数".split()
    for name,entries in (("ceiling-check.csv",leaders),("boundary-check.csv",boundary)):
        tab(stage/"official"/name,cols,([k[0],k[1],CN[k[2]],v,results[k],results[k]-v,394221,32768] for k,v in sorted(entries.items())))

def publish(source=None):
    inputs,done=caches(source);verify(inputs["Artificer"])
    inputs["Artificer"]=done
    if any(not (done/f"Artificer-{i}-all.json").exists() for i in range(1,21)):raise ValueError("职业等级计算仍未完成")
    before=HERE/"elemental-prior.csv"
    columns=["身份","范围","子职／底盘","Tier","分项","查档用未舍入%","DPR评级","条件EX见证"]
    if not before.exists():tab(before,columns,([r[c] for c in columns] for r in read(OUT/"official/tiers.csv") if selected(r)))
    dest=done/"publication"
    done_stage=done/"published-stage.json"
    if not done_stage.exists():
        dest.mkdir(exist_ok=True)
        from dpr.resource_matrix.subclasses.deployment_ex import write_records
        with tempfile.TemporaryDirectory(dir=done) as temp:
            stage=Path(temp);write_all(inputs,stage,256,8192,SEED)
            save_previous_comparison(OUT,stage);named_target(stage)
            folder=stage/"official"
            write_records(folder/"deployment-ex.csv",folder/"profiles.csv.gz",folder/"deployment-profiles.csv.gz")
            regrade_published(stage,256,8192,SEED);save_deployment_comparison(OUT,stage)
            update_ceilings(stage,done)
            for f in sorted(stage.rglob("*")):
                if f.is_file():
                    target=dest/f.relative_to(stage);target.parent.mkdir(parents=True,exist_ok=True);os.replace(f,target)
        done_stage.write_text(json.dumps({"verified":True,"samples":8192}),"utf-8")
    for name in ("tiers.csv","levels.csv","official/tiers.csv","official/levels.csv","official/party-tiers.csv","official/adoption.csv","official/class-ceilings.csv","official/sources.csv","official/deployment-profiles.csv.gz"):
        old=(r for r in read(OUT/name) if not selected(r));new=(r for r in read(dest/name) if not selected(r))
        from itertools import zip_longest
        for x,y in zip_longest(old,new):
            if x!=y:
                left=x or {};right=y or {}
                raise ValueError(("存在无关身份变化",name,left.get("身份"),[(k,left.get(k),right.get(k)) for k in left.keys()|right.keys() if left.get(k)!=right.get(k)][:4]))
    profile="official/profiles.csv.gz"
    oldprofiles=(r for r in read(OUT/profile) if "〔仿制元素" not in r["配置"])
    newprofiles=(r for r in read(dest/profile) if "〔仿制元素" not in r["配置"])
    for x,y in zip_longest(oldprofiles,newprofiles):
        if x is None or y is None:raise ValueError("常规配置表行数变化")
        if selected(y) and int(y["等级"])>=10:
            prior=float(x.pop("中央权重"));now=float(y.pop("中央权重"))
            # The command is repeatable when the elemental cohort is already published.
            if abs(now-5*prior/6)>1e-12 and abs(now-prior)>1e-12:raise ValueError(("旧配置份额",y["身份"],prior,now))
        if x!=y:raise ValueError(("旧固定配置实值变化",x["身份"],x["等级"],x["分项"],x["配置"]))
    prior={tuple(x[k] for k in ("身份","Tier","分项")):x for x in read(before)}
    changes=[]
    for r in read(dest/"official/tiers.csv"):
        if selected(r):
            key=tuple(r[k] for k in ("身份","Tier","分项"));old=prior[key];value=r["查档用未舍入%"]
            changes.append([*key,r["子职／底盘"],old["查档用未舍入%"],value,float(value)-float(old["查档用未舍入%"]),
                            old["DPR评级"],r["DPR评级"],r["条件EX见证"]])
    tab(HERE/"elemental-changes.csv","身份 Tier 分项 对象 旧实值% 新实值% 净变pp 旧档 新档 条件EX".split(),changes)
    # Preflight completes before touching any public file. Publication files
    # are copied to siblings then atomically replaced; retries are idempotent.
    for f in sorted(dest.rglob("*")):
        if not f.is_file():continue
        target=OUT/f.relative_to(dest);target.parent.mkdir(parents=True,exist_ok=True)
        if target.is_file():
            with target.open("rb") as old,f.open("rb") as new:
                if hashlib.file_digest(old,"sha256").digest()==hashlib.file_digest(new,"sha256").digest():continue
        with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as tmp:
            with f.open("rb") as src:shutil.copyfileobj(src,tmp)
        os.replace(tmp.name,target)
    print("正式阶段格",len(changes),"换档",sum(r[-3]!=r[-2] for r in changes))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--source",type=Path);a=p.parse_args();publish(a.source)
