"""从两个版本的原始百分点、复投和公开映射再次独立核对发布值。"""
from collections import Counter,defaultdict
from decimal import Decimal
from pathlib import Path
from statistics import mean
import gzip,hashlib,json,re
from rank import (HERE,TRIAL,PREVIOUS,CACHE,BASE,CLASSES,SUBS,SUBJECTS,SHELLS,GRADES,TIERS,
                  TIER_LEVELS,CARDS,FIELDS,GROUPS,comparison,rows,project,emit)
from shared import ROOT,SUB
from publish_trial import slug

def digest(path):
    with path.open("rb") as stream:return hashlib.file_digest(stream,"sha256").hexdigest()

def close(a,b,tol=1e-8):
    if abs(float(a)-float(b))>tol:raise ValueError((a,b,tol))

def audit():
    data=list(rows(HERE/"scores.csv"));idx={(r["身份"],int(r["Tier"])):r for r in data}
    assert len(idx)==len(data)==604 and Counter(r["范围"] for r in data)=={"底盘":52,"官方子职":540,"EGW对照":12}
    assert "Fighter/Banneret/FRHoF" in SUBJECTS and all("Purple Dragon Knight (Banneret)" not in k for k in SUBJECTS)
    cost={n:w for n,w in FIELDS};close(sum(cost.values()),.22)
    with (HERE/"run.json").open(encoding="utf8") as f:receipt=json.load(f)
    assert receipt["n"]==2048 and receipt["seeds"][0]!=receipt["seeds"][1]
    for p,s in receipt["inputs"].items():assert digest(ROOT/p)==s,p
    arc=json.loads((TRIAL/"run-measured.json").read_text("utf8"))
    assert receipt["profiles"]==arc["inputs"] and receipt["world"]==arc["world.json.gz"]
    seen=set();base_tot=defaultdict(float);stage=defaultdict(lambda:[0.,0.]);neg=Counter();rescue={}
    for r in rows(HERE/"functional-fields.csv.gz"):
        k,lv=int(r["现场0或1"]),int(r["等级"])
        who,topic,locked=r["身份"],r["岗位"],int(r["动作和专注另有占用"])
        row=who,lv,topic,k,locked
        assert who in SUBJECTS and row not in seen;seen.add(row)
        z=[tuple(float(r[owner+rep]) for rep in "甲乙") for owner in ("本人","替补","诗人")]
        assert all(0<=v<=1 for pair in z for v in pair)
        vals=[comparison(*z,j) for j in range(2)]
        a,b=mean(v[0] for v in vals),mean(v[1] for v in vals)
        close(a,r["混合队归因pp"]);close(b,r["诗人队归因pp"])
        t=int(r["Tier"]);lo,hi=TIER_LEVELS[t-1]
        if not locked:
            base_tot[who,t]+=cost[topic]*(a+b)/2/(2*(hi-lo+1))
            group=stage[who,t,topic]
            group[0]+=a/(2*(hi-lo+1));group[1]+=b/(2*(hi-lo+1))
            if who in ("Artificer","Artificer/Artillerist/EFA") and lv in (10,20) and topic=="到时恢复一名伤者":
                rescue[who,lv,k]=z[0]
        if (topic=="社交与交涉" and ((t,k)==(1,0) or (t,k)==(4,1))) or topic=="制造、补给与长期准备" and (t,k)==(4,1):
            expected=0 if topic.startswith("制造") else 1
            assert all(v==expected for pair in z for v in pair)
            assert a==b==0;neg[t,topic]+=1
    assert len(seen)==151*20*46 and len(neg)==3
    for lv in (10,20):
        for case in range(2):
            for a,b in zip(rescue["Artificer",lv,case],rescue["Artificer/Artillerist/EFA",lv,case]):
                assert b+.015>=a,(lv,case,"架炮不能挤掉本来可用的施救")
    stage_count=0
    for r in rows(HERE/"functional-tiers.csv"):
        who,t,i=r["身份"],int(r["Tier"]),r["岗位"]
        q=stage[who,t,i];close(q[0],r["混合队归因pp"]);close(q[1],r["诗人队归因pp"])
        close(mean(q)*cost[i],r["加权后计入总评pp"])
        close(mean(q)-mean(stage[SUBJECTS[who],t,i]),r["较本职本岗位净增差pp"]);stage_count+=1
    assert stage_count==151*4*17
    purelast={(r["身份"],int(r["Tier"])):r for r in rows(TRIAL/"scores.csv")}
    totals=defaultdict(lambda:[0.,0.]);increment=defaultdict(float);harm=defaultdict(float)
    for r in rows(HERE/"contributions.csv.gz"):
        key=r["身份"],int(r["Tier"]);g=r["模块"];keep=float(r["原模块保留率"])
        close(keep,.25 if g=="护持" else .5)
        for i,s in enumerate(("混合","诗人队")):
            old=float(r["五日版"+s+"贡献pp"]);v=float(r["新场合"+s+"贡献pp"])
            delta=v-(1-keep)*old;close(delta,r[s+"差pp"]);totals[key][i]+=old*keep+v
            if g=="伤害":harm[key]+=v/2
            else:increment[key]+=v/2
    maps={int(r["Tier"]):tuple(float(r[k]) for k in ("净增中心pp","档序中心","每pp斜率")) for r in rows(HERE/"conversion.csv")}
    for (k,t),r in idx.items():
        key=k,t;close(base_tot[key],increment[key])
        expected=mean(totals[key])+.5*float(purelast[key]["新五日净增pp"])
        close(expected,r["最终扩展净增pp"]);close(expected-float(purelast[key]["新扩展净增pp"]),sum(float(r[g+"差pp"]) for g in GROUPS))
        _,val,letter=project(expected,maps[t],r["资格上限"])
        close(val,r["综合定档分"]);assert letter==r["综合档"]==GRADES[min(13,int(Decimal(r["综合定档分"])//5))]
        p=BASE/"sheets"/(k+".md") if k in CLASSES else SUB/"reviews"/(slug(SUBS[k])+".md")
        assert f"| T{t} | **{letter}（{val:.3f}）**" in p.read_text("utf8").split("## 最终综合定档与岗位差额")[1]
    opp=list(rows(HERE/"damage-opportunities.csv"));assert len(opp)==32 and all(r["阶内权重"]=="1/8" for r in opp)
    shares=list(rows(HERE/"damage-weights.csv"))
    for t in TIERS:
        share=[r for r in shares if int(r["Tier"])==t]
        assert len(share)==6
        close(sum(float(r["占全评%"]) for r in share),10)
        close(sum(float(r["占伤害部分%"]) for r in share),100)
    dd=defaultdict(list)
    for r in rows(HERE/"damage-fields.csv.gz"):dd[r["身份"],int(r["Tier"])].append((float(r["混合净增pp"])+float(r["诗人队净增pp"]))/2)
    for k,t in idx:close(.05*mean(dd[k,t]),harm[k,t])
    text=(HERE/"index.md").read_text("utf8")
    assert re.findall(r"/sheets/([A-Za-z]+)\.md",text.split("## 第一部分")[1].split("## 第二部分")[0])==sorted(CLASSES)
    assert "purple-dragon-knight-banneret-scag" not in text
    for t in TIERS:
        published=[l for l in text.split(f"### T{t}\n")[1].split("### ")[0].splitlines() if re.match(r"\| \d+ \|",l)]
        order=sorted([r for r in data if r["范围"]=="官方子职" and int(r["Tier"])==t],key=lambda r:(-Decimal(r["综合定档分"]),r["身份"].casefold()))
        assert len(published)==len(order)==135;prev=None
        for i,(line,r) in enumerate(zip(published,order),1):
            v=Decimal(r["综合定档分"])
            if v!=prev:pos=i;prev=v
            assert line.startswith(f"| {pos} |") and slug(SUBS[r["身份"]])+".md)" in line and f"**{r['综合档']}（{v:.3f}）**" in line
    assert len(list(rows(HERE/"folds.csv")))==52
    for p in (HERE/"index.md",HERE/"design.md",HERE/"tasks.md",HERE/"protocol.md",HERE/"findings.md"):
        for link in re.findall(r"\]\(([^)\n]+)\)",p.read_text("utf8")):
            if not link.startswith(("http","#")):assert (p.parent/link.partition("#")[0]).is_file(),(p,link)
    files=[*HERE.glob("*.py"),*HERE.glob("*.mjs"),HERE/"field-settings.json",HERE/"run.json",HERE/"scores.csv",HERE/"functional-fields.csv.gz",
           HERE/"functional-tiers.csv",HERE/"contributions.csv.gz",HERE/"damage-fields.csv.gz",HERE/"damage-weights.csv",HERE/"eligibility.csv",HERE/"field-gates.csv.gz",
           TRIAL/"day-levels.csv.gz",TRIAL/"scores.csv",PREVIOUS/"components.csv.gz",ROOT/"docs/work-notes/dpr-class-matrix/official/profiles.csv.gz"]
    source_data=ROOT/"5etools-src/data"
    for book in {r["书目"] for r in rows(HERE/"sites.csv")}:files.append(source_data/f"adventure/adventure-{book}.json")
    for g in json.loads((HERE/"field-settings.json").read_text("utf8"))["threats"]:
        files.extend(source_data/f"bestiary/bestiary-{q['source'].lower()}.json" for q in g)
    emit("sources.csv",["来源或产物","字节数","SHA256"],((f.relative_to(ROOT).as_posix(),f.stat().st_size,digest(f)) for f in sorted(set(files))))
    print("604 个最终分、135×4 排序、10,268 个逐阶岗位、两队归因、三类零增量对照与 151 份单页一致。")
if __name__=="__main__":audit()
