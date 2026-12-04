"""对已经测过的物理条件重新设定方案采用率、预备动作与两战间隔。"""
import argparse,json,sys,gzip,csv
from math import fsum
from collections import defaultdict
from statistics import mean
from elemental_batch import caches,OUT
from sourcebook import HERE,write,SUBS
from dpr.resource_matrix.model import LANES,CN,TIER_LEVELS,targets
from dpr.resource_matrix.scoring import grade,bands_for,RANKS
from dpr.resource_matrix.subclasses.adoption import probabilities
from dpr.resource_matrix.subclasses.artificer_elements import SHARE,WARNING,CLOCKS,inventory,timing_weights,TIMING_NAMES


def published_data():
    root=OUT/"official";raw=defaultdict(lambda:defaultdict(lambda:defaultdict(dict)));weights=defaultdict(dict)
    lanes={v:k for k,v in CN.items()}
    with gzip.open(root/"profiles.csv.gz","rt",encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            owner=row["身份"]
            if owner.split("/")[0]!="Artificer":continue
            lv=int(row["等级"]);name=row["配置"];w=float(row["中央权重"])
            option=("@elements " if "〔仿制元素宝石／器具〕" in name else "")+name
            weights[lv,owner][option]=w
            raw[lv][owner][option][lanes[row["分项"]]]={"base":float(row["条件未舍入%"]),"noLongPrep":float(row["无额外部署机会%"]),"deployments":{}}
    rev={v:k for k,v in TIMING_NAMES.items()}
    with gzip.open(root/"deployment-profiles.csv.gz","rt",encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if row["身份"].split("/")[0]!="Artificer" or "〔仿制元素宝石／器具〕" not in row["固定构筑"]:continue
            scope="+".join(rev.get(bit,bit) for bit in row["部署条件"].split("＋"))
            raw[int(row["等级"])][row["身份"]]["@elements "+row["固定构筑"]][lanes[row["分项"]]]["deployments"][scope]={
                "weights":{"base":float(row["中央出现率"])},"base":float(row["条件加权有效%"])}
    if not any("@elements" in o for choices in weights.values() for o in choices):raise ValueError("正式物品路线尚未发布")
    return raw,weights

def probabilities_at(notice,retained):
    return {f"element_{wave}_{lead}_{int(live)}":p*.5*(1 if wave==1 else retained if live else 1-retained)
            for wave in (1,2) for lead,p in zip(WARNING,notice) for live in ((False,) if wave==1 else (False,True))}

def run(source=None,from_cache=False):
    saved,recorded=({}, {}) if from_cache else published_data()
    folder=caches(source)[1] if from_cache else None
    agg=defaultdict(list);components=defaultdict(list);rows=[]
    cases={"中心":probabilities_at(CLOCKS["base"][0],.4),"临场且隔90分钟":probabilities_at((1,0,0),0),
           "临场且隔20分钟":probabilities_at((1,0,0),.8),"全预警且隔90分钟":probabilities_at((0,0,1),0),
           "全预警且隔20分钟":probabilities_at((0,0,1),.8),
           "同预警，间隔90分钟":probabilities_at(CLOCKS["base"][0],0),
           "同预警，间隔20分钟":probabilities_at(CLOCKS["base"][0],.8)}
    lvrows=[]
    for lv in range(1,21):
        raw=json.loads((folder/f"Artificer-{lv}-all.json").read_bytes()) if from_cache else saved[lv]
        for key,builds in raw.items():
            spec=SUBS.get(key);w=probabilities("Artificer",lv,spec) if from_cache else recorded[lv,key]
            regular={k:v for k,v in w.items() if "@elements" not in k}
            elem={k:v for k,v in w.items() if "@elements" in k}
            def average(parts,fn):return fsum(weight*fn(k) for k,weight in parts.items())/fsum(parts.values())
            for lane in LANES:
                parent=average(regular,lambda k:builds[k][lane]["base"])
                def selected(k,timing):
                    x=builds[k][lane];scopes=x["deployments"]
                    if not scopes:return x["base"]
                    vals=[]
                    for tag,p in timing.items():
                        matches=[rec for name,rec in scopes.items() if tag in name.split("+") and rec["weights"]["base"]>0]
                        mass=fsum(row["weights"]["base"] for row in matches)
                        if mass:vals.append(p*fsum(row["weights"]["base"]*row["base"] for row in matches)/mass)
                    return fsum(vals) if vals else x["base"]
                scores={n:average(elem,lambda k:selected(k,p)) if elem else parent for n,p in cases.items()}
                if elem:
                    independent=average(elem,lambda k:builds[k][lane]["base"])
                    if abs(independent-scores["中心"])>1e-8:raise ValueError((lv,key,lane,independent,scores))
                s=SHARE if elem else 0.
                profile=[parent,*(parent+s*(v-parent) for v in scores.values()),parent+s/2*(scores["中心"]-parent),
                         parent+2*s*(scores["中心"]-parent),scores["中心"]]
                t=next(i for i,(a,b) in enumerate(TIER_LEVELS,1) if a<=lv<=b)
                agg[key,t,lane].append(profile)
                base_empty=average(regular,lambda k:builds[k][lane]["noLongPrep"])
                def empty(k):
                    x=builds[k][lane]
                    return x["deployments"].get("ordinary",x["deployments"].get("常态",x))["base"]
                fixed=average(elem,empty) if elem else base_empty
                cold=average(elem,lambda k:builds[k][lane]["noLongPrep"]) if elem else base_empty
                cost=s*(base_empty-fixed);startup=s*(cold-fixed);time_gain=s*((scores["中心"]-cold)-(parent-base_empty))
                if abs((-cost+startup+time_gain)-(profile[1]-parent))>1e-8:raise ValueError(("付费不闭合",key,lv,lane))
                components[key,t,lane].append((cost,startup,time_gain,profile[1]-parent))
                lvrows.append([key,lv,t,CN[lane],*profile])
    head=["旧路线","新中心",*tuple(cases)[1:],"采用率1/12","采用率1/3","全选元素路线"]
    write("elemental-level-sensitivity.csv",["身份","等级","Tier","分项",*head],lvrows)
    boundaries=[]
    for (key,t,lane),records in agg.items():
        vals=[mean(c) for c in zip(*records)]
        rows.append([key,t,CN[lane],*vals,*(grade(lane,x,t) for x in vals)])
        slope=vals[-1]-vals[0]
        if abs(slope)>1e-10:
            for rank,cut in zip(RANKS,bands_for(lane,t)):
                needed=(cut-vals[0])/slope
                if cut>0 and 0<=needed<=1:
                    boundaries.append([key,t,CN[lane],rank,cut,needed,"上穿" if slope>0 else "下穿",
                                       "中央采用率已跨越" if needed<=SHARE else "仅高采用率跨越"])
    write("elemental-sensitivity.csv",["身份","Tier","分项",*(h+"%" for h in head),*(h+"档" for h in head)],rows)
    write("elemental-costs.csv","身份 Tier 分项 放弃旧方案成本pp 冷启动净赚pp 预警与跨场留存净赚pp 总净变pp".split(),
          [[key,t,CN[lane],*(mean(q) for q in zip(*v))] for (key,t,lane),v in components.items()])
    write("elemental-adoption-boundaries.csv","身份 Tier 分项 档线 线值% 合格等级所需采用份额 方向 中心判读".split(),boundaries)
    clocks=[]
    for lv in (10,11,12,14,18):
        for arm in ((False,True) if lv==12 else (False,)):
            hard=inventory(lv,armor=arm);first=hard[:(len(hard)+1)//2]
            # One activation at the end of each six-second action. The final body's turn
            # can last until a different instant than the first. Exactly 3,600 is expired.
            start=-6*len(first)
            times=[(kind,start+6*(j+1)) for j,(kind,_) in enumerate(first)]
            for second in (1200,3593,3599,3600,3612,5400):
                live=[g for g,when in times if second-when<3600]
                clocks.append([lv,"装甲师" if arm else "底盘",second," / ".join(f"{g}@{n}" for g,n in times),"".join(live) or "无",len(live)])
    write("elemental-clock.csv","等级 方案 第二场起始秒 第一场各元素激活秒 仍在的一场元素 剩余数".split(),clocks)
    print("逐级",len(lvrows),"阶段",len(rows),"临界时钟",len(clocks))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--cache",action="store_true");a=p.parse_args();run(from_cache=a.cache)
