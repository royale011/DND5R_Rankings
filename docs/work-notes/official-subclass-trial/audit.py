"""从公开的稀疏证据独立重组阶段分项和整队净增；不要求仍持有工作缓存。"""
import csv,gzip,hashlib,json,re
from collections import Counter,defaultdict
from decimal import Decimal
from fractions import Fraction as F
from pathlib import Path
from statistics import mean
from sourcebook import HERE,BASE,SUBS,ROOT,CLASSES,all_features,stable
from common import read,DPR,TIER_LEVELS
from trial import AXES
from publish_trial import DAMAGE,slug
from seat_verdicts import VERDICTS
from dpr.resource_matrix.scoring import grade
from dpr.resource_matrix.model import CN
from dpr.resource_matrix.subclasses.artificer_elements import SHARE
from seat_score import SCORE_COLUMN,grade_with_score

def gz(name):
    with gzip.open(HERE/name,"rt",encoding="utf-8-sig",newline="") as f:yield from csv.DictReader(f)
def close(a,b,eps=1e-8):return abs(float(a)-float(b))<eps

def check_weighted_preview(builds):
    preview=(HERE/"weighted-overall-preview.md").read_text("utf-8")
    first,*tables=re.split(r"^### T[1-4]$",preview,flags=re.M)
    assert re.findall(r"^### (T[1-4])$",preview,re.M)==["T1","T2","T3","T4"]
    base={(r["职业"],r["Tier"]):r for r in read(BASE/"overall-candidates.csv")}
    rows=re.findall(r"^\| \[.*?\]\(\.\./base-class-trial/sheets/(\w+)\.md\) \| (.+) \|$",first,re.M)
    assert [key for key,_ in rows]==sorted(CLASSES)
    for key,cells in rows:
        expected=[base[CLASSES[key],str(t)] for t in range(1,5)]
        labels=[grade_with_score(r["综合候选"],r[SCORE_COLUMN]) for r in expected]
        assert cells.split(" | ")==labels
        page=(BASE/"sheets"/(key+".md")).read_text("utf-8")
        assert all(f"| T{t} | **{label}** |" in page for t,label in enumerate(labels,1))

    for t,table in enumerate(tables,1):
        official=[r for r in builds if r["范围"]=="官方子职" and int(r["Tier"])==t]
        official.sort(key=lambda r:(-Decimal(r[SCORE_COLUMN]),r["身份"].casefold()))
        rows=[line.strip("|").strip().split(" | ") for line in table.splitlines() if re.match(r"^\| \d+ \|",line)]
        assert len(rows)==len(official)==136
        for cells,r in zip(rows,official):
            value=Decimal(r[SCORE_COLUMN])
            place=1+sum(Decimal(other[SCORE_COLUMN])>value for other in official)
            s=SUBS[r["身份"]]
            assert cells==[str(place),r["职业"],f"[{r['子职']}（{s.source}）](reviews/{slug(s)}.md)",
                           grade_with_score(r["子职候选"],value),f"{Decimal(r['混合相对替补pp']):.4f}",
                           f"{Decimal(r['诗人相对替补pp']):.4f}"]
    for r in builds:
        s=SUBS[r["身份"]]
        page=(HERE/"reviews"/(slug(s)+".md")).read_text("utf-8")
        b=base[r["职业"],r["Tier"]]
        prefix=f"| T{r['Tier']} | {grade_with_score(b['综合候选'],b[SCORE_COLUMN])} → **{grade_with_score(r['子职候选'],r[SCORE_COLUMN])}** |"
        assert prefix in page,(s.key,r["Tier"])

def check():
    digest=lambda r:hashlib.sha256(stable(r).encode()).hexdigest()
    for book,lvcol,namecol,hashcol,take in (
        ("features.csv","生效等级","原文特性","指纹",lambda s:s.features),
        ("hero-replacements.csv","等级","替换或特殊本职特性","规则指纹",lambda s:all_features(s.key)[len(s.features):]),
    ):
        expected=Counter((s.key,lv,r["name"],digest(r)) for s in SUBS.values() for lv,r in take(s))
        recorded=Counter((r["身份"],int(r[lvcol]),r[namecol],r[hashcol]) for r in read(HERE/book))
        if recorded!=expected:raise ValueError(("来源指纹不符",book,(expected-recorded).most_common(1),(recorded-expected).most_common(1)))
    rows=read(HERE/"tiers.csv")
    idx={(r["身份"],int(r["Tier"]),r["分项"]):r for r in rows}
    if len(rows)!=len(idx) or len(rows)!=139*4*17:raise ValueError("十七项身份不完整")
    counts=Counter(r["范围"] for r in rows)
    assert counts=={"官方子职":136*4*17,"EGW对照":3*4*17}
    parent={(r["职业"],int(r["Tier"]),r["分项"]):r for r in read(BASE/"base-scores.csv")}
    official={(r["身份"],int(r["Tier"]),r["分项"]):r for r in read(DPR/"tiers.csv")}
    delta=defaultdict(F);totals=defaultdict(F)
    for r in gz("level-changes.csv.gz"):
        k=(r["身份"],int(r["Tier"]),r["分项"]);j="ABCD".index(r["题目"])
        intrinsic,adoption,total=map(F,(r["同配置净增"],r["构筑份额差"],r["全配置净增"]))
        assert intrinsic+adoption==total
        assert F(r["入围配置占比"])*(F(r["同配置子职成功率"])-F(r["同配置底盘成功率"]))==intrinsic
        delta[k]+=total*(40,25,20,15)[j]
    for k,r in idx.items():
        b=parent[r["职业"],k[1],k[2]];x=F(r["子职实值"])
        assert F(r["底盘实值"])==F(b["实值"]) and x-F(r["底盘实值"])==F(r["差量"])
        if k[2] in DAMAGE:
            v=official[k];assert r["子职实值"]==v["查档用未舍入%"] and r["子职档"]==v["DPR评级"] and r["条件EX"]==v["条件EX见证"]
        else:
            lo,hi=TIER_LEVELS[k[1]-1];baseline=F(b["替补达成%"])
            expected=F(b["实值"])+100*delta[k]/((hi-lo+1)*(100-baseline))
            if x!=expected:raise ValueError(("阶段差量无法由逐级证据重建",k,x,expected))
            if r["记录类型"]=="引用底盘":assert not delta[k]
    for r in gz("career-inputs.csv.gz"):totals[r["身份"],int(r["等级"])]+=F(r["配置份额"])
    assert len(totals)==139*20 and all(v==1 for v in totals.values())
    parties=defaultdict(list);witness=0
    for r in gz("seat-scenarios.csv.gz"):
        if r["战斗%"]=="60" and r["余位"]=="1":parties[r["身份"],r["Tier"],r["队伍"]].append(r)
        assert close(float(r["底盘整队%"])+float(r["相对底盘pp"]),r["子职整队%"])
    builds=read(HERE/"overall.csv")
    assert len(builds)==139*4
    for r in builds:
        daily_gains=[]
        for shell,field in (("混合队","混合相对底盘pp"),("同阶诗人队","诗人相对底盘pp")):
            vals=parties[r["身份"],r["Tier"],shell];assert len(vals)==3
            assert close(mean(float(x["相对底盘pp"]) for x in vals),r[field])
            daily_gains.extend(F(x["子职整队%"])-F(x["同队替补%"]) for x in vals)
        # The score records nine decimals, and the six paired day outcomes record twelve.
        assert abs(F(r[SCORE_COLUMN])-sum(daily_gains)/6)<=F(51,10**11)
    check_weighted_preview(builds)
    dist=read(HERE/"functional-distribution.csv");assert len(dist)==44
    assert all(int(r["第一方样本"])==136 for r in dist)
    for s in SUBS.values():
        f=HERE/"reviews"/(slug(s)+".md");data=f.read_text("utf-8")
        for ax in (*DAMAGE,*AXES):assert data.count("| "+ax+" |")==1,(s.key,ax)
        for dest in re.findall(r"\]\(([^\n)]+)\)",data):
            if not dest.startswith(("http","https","#")):assert (f.parent/dest.split("#")[0]).exists(),(f,dest)
    changes=read(HERE/"elemental-changes.csv");sensitivity=read(HERE/"elemental-sensitivity.csv")
    assert len(changes)==len(sensitivity)==7*4*6
    ne={(r["身份"],r["Tier"],r["分项"]):r for r in changes}
    costs={(r["身份"],r["Tier"],r["分项"]):r for r in read(HERE/"elemental-costs.csv")}
    assert costs.keys()==ne.keys()
    for r in sensitivity:
        key=r["身份"],r["Tier"],r["分项"];off=ne[key]
        assert close(r["旧路线%"],off["旧实值%"]) and close(r["新中心%"],off["新实值%"])
        assert close(2*float(r["采用率1/12%"])-float(r["旧路线%"]),r["新中心%"])
        assert close(2*float(r["新中心%"])-float(r["旧路线%"]),r["采用率1/3%"])
        assert close((float(r["同预警，间隔20分钟%"])+float(r["同预警，间隔90分钟%"]))/2,r["新中心%"])
        cost=costs[key]
        assert close(float(cost["冷启动净赚pp"])+float(cost["预警与跨场留存净赚pp"])-float(cost["放弃旧方案成本pp"]),off["净变pp"])
    for r in read(HERE/"elemental-clock.csv"):
        t=int(r["第二场起始秒"])
        live=[kind for entry in r["第一场各元素激活秒"].split(" / ") for kind,when in [entry.split("@")] if t-int(when)<3600]
        assert ("".join(live) or "无")==r["仍在的一场元素"] and len(live)==int(r["剩余数"])
    for path in HERE.glob("boundary-*.csv"):
        for r in read(path):
            formal=ne[r["身份"],r["Tier"],r["分项"]]
            assert close(r["正式值%"],formal["新实值%"]) and r["正式档"]==formal["新档"]
    print(dict(counts),"正式 DPR 逐格相同。用底盘与逐级差量还原",len(delta),"个功能格，核对",len(builds),"个席位和",len(changes),"个奇械师阶段格。")
if __name__=="__main__":check()
