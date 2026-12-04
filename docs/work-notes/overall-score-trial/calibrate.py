"""相邻档使用等宽项目刻度。逐角色输入在读旧字母之前已经测定。"""
from collections import Counter,defaultdict
from statistics import mean,median
from shared import *
from missions import OLD,WARD,INIT,SAVE,CRITICAL,CIVIL,guard_margin
from dpr.resource_matrix.model import TIER_LEVELS
import json

MANIFEST=ROOT/".codex/skills/official-dnd-ranking-review/references/ranking-scale.json"
spec=json.loads(MANIFEST.read_text("utf-8-sig"))
GRADES=tuple(reversed(spec["orders"][spec["active_overall_scale_version"]]))
INDEX={g:i for i,g in enumerate(GRADES)}
STEP=5
PRECISION=3
STYLES=("中心","原三日35%","原三日65%","后援分线25%","后援分线75%","战斗40%","战斗75%")


def existing():
    lut={v:k for k,v in CLASSES.items()}
    result={(lut[r["职业"]],int(r["Tier"])):(r["综合候选"],float(r["两队等权总分pp"])) for r in rows(BASE/"overall-candidates.csv")}
    result.update({(r["身份"],int(r["Tier"])):(r["子职候选"],float(r["两队等权总分pp"])) for r in rows(SUB/"overall.csv")})
    return result


def old_variants():
    lut={v:k for k,v in CLASSES.items()};out={}
    for r in rows(BASE/"seat-days.csv"):
        if (r["起始剩余槽方案"],r["装备"],r["日程"])==("1","中心","三日等值"):
            out[lut[r["职业"]],int(r["Tier"]),r["队伍"],int(r["战斗权重%"])]=float(r["席位净增pp"])
    temp=defaultdict(list)
    for r in rows(SUB/"seat-scenarios.csv.gz"):
        if r["余位"]=="1":
            temp[r["身份"],int(r["Tier"]),r["队伍"],int(r["战斗%"])].append(float(r["相对替补pp"]))
    out.update({k:mean(v) for k,v in temp.items()})
    return out


def totals():
    orig=old_variants();components=defaultdict(lambda:defaultdict(lambda:[0.]*5));mass=Counter()
    for r in rows(HERE/"mission-levels.csv.gz"):
        key,t,f=r["身份"],int(r["Tier"]),r["任务"];lo,hi=TIER_LEVELS[t-1]
        scale=float(r["出现权重"])/(hi-lo+1);dest=components[key,t][f];mass[key,t]+=scale
        for i,col in enumerate(("混合中心pp","诗人中心pp","后援分线pp","混合合流pp","诗人合流pp")):
            if r[col]:dest[i]+=float(r[col])*scale
    records={}
    for (key,t),d in components.items():
        assert abs(mass[key,t]-1)<1e-9
        mixed=sum(x[0] for x in d.values());bard=sum(x[1] for x in d.values())
        prev=mean(orig[key,t,s,60] for s in SHELLS);a=mean(d[OLD][:2])
        if abs(2*a-prev)>1e-8:raise ValueError(("原三日重建",key,t,2*a,prev))
        full=(mixed+bard)/2;extra=full-a
        styles={"中心":full}
        for share in (.35,.65):
            styles[f"原三日{share:.0%}"]=share*prev+(1-share)*extra*2
        for alone in (.25,.75):
            styles[f"后援分线{alone:.0%}"]=a+sum(alone*x[2]+(1-alone)*(x[3]+x[4])/2 for f,x in d.items() if f!=OLD)
        civil=sum(mean(d[f][:2]) for f in CIVIL)
        for combat in (40,75):
            styles[f"战斗{combat}%"]=mean(orig[key,t,s,combat] for s in SHELLS)/2+(extra-civil)*combat/60+civil*(100-combat)/40
        records[key,t]=(mixed,bard,styles)
    return records,components


def eligibility(factor=1.,write_details=True,ward_override=None):
    by=defaultdict(lambda:defaultdict(list))
    for r in rows(HERE/"residual-levels.csv.gz"):
        key=r["身份"];lv=int(r["等级"]);tag=r["残差检验"]
        outcome=float(r["覆盖约束后的差pp"])
        if ward_override is not None and tag=="守闸兼任":outcome=ward_override[key,lv]
        if outcome>=factor*float(r["需超替代pp"])-1e-10:by[key,int(r["Tier"])][tag].append(lv)
    output={};details=[]
    for key in SUBJECTS:
        for t,(lo,hi) in enumerate(TIER_LEVELS,1):
            needed=(hi-lo+1)//2+1;d=by[key,t]
            passed=[tag for tag,levels in d.items() if tag!="同回合双重见证" and len(levels)>=needed]
            joint=len(d.get("同回合双重见证",()))>=needed
            highest="S++" if joint and "常态伤害" in passed and any(tag in passed for tag in (INIT,SAVE,CRITICAL)) else "S+" if passed else "S"
            output[key,t]=(highest,passed,joint)
            for tag,levels in d.items():
                details.append([key,t,tag,",".join(map(str,levels)),len(levels),needed,len(levels)>=needed])
    if write_details:write("eligibility.csv","身份 Tier 残差检验 可兑现等级 覆盖等级数 需覆盖等级数 覆盖过线".split(),details)
    return output


def fit(points):
    """One median per class and old rank. A supported rank needs two classes.
    Estimate an increasing score -> ordinal map and shrink tier slopes toward the cross-tier slope."""
    grouped=defaultdict(lambda:defaultdict(set))
    for key,t,q,grade in points:
        grouped[t,grade][SUBJECTS[key]].add(round(q,8))
    by={t:[] for t in TIERS};anchors=[]
    for (t,g),classes in grouped.items():
        if len(classes)<2:continue
        per_class={k:median(q) for k,q in classes.items()}
        rank=INDEX[g]+.5;weight=1/max(4,len(classes))
        by[t].extend((x,rank,weight) for x in per_class.values())
        anchors.append((t,g,len(classes),median(per_class.values()),per_class))
    moments={}
    for t,data in by.items():
        if not data:raise ValueError(("缺少跨职业参照",t))
        n=sum(w for x,y,w in data);x0=sum(w*x for x,y,w in data)/n;y0=sum(w*y for x,y,w in data)/n
        xx=sum(w*(x-x0)**2 for x,y,w in data);xy=sum(w*(x-x0)*(y-y0) for x,y,w in data)
        moments[t]=x0,y0,xx,xy
    prior=sum(v[3] for v in moments.values())/sum(v[2] for v in moments.values())
    if prior<=0:raise ValueError("各阶共同斜率不为正，不能作单调标定")
    result={}
    for t,(x0,y0,xx,xy) in moments.items():
        # Two common reference points, each 5 percentage points away from the tier center.
        slope=(xy+50*prior)/(xx+50)
        result[t]=(x0,y0,slope if slope>0 else prior)
    return result,anchors


def project(q,mapping,ceiling):
    x0,y0,slope=mapping
    raw=STEP*(y0+slope*(q-x0))
    lower=STEP*INDEX[ceiling];upper=lower+STEP
    adjusted=raw
    if ceiling!=GRADES[-1]:
        if raw>lower:
            excess=raw-lower
            adjusted=lower+STEP*excess/(STEP+excess)
        upper-=10**-PRECISION
    score=min(upper,max(0.,round(adjusted,PRECISION)))
    rank=GRADES[min(len(GRADES)-1,int(score//STEP))]
    return raw,round(score,PRECISION),rank


def check_metrics(guesses):
    dist=[abs(INDEX[a]-INDEX[b]) for a,b in guesses]
    return len(dist),sum(n==0 for n in dist),sum(n<=1 for n in dist),mean(dist)


def repeat_ward(filename):
    data={};aggregate=Counter();gate={}
    for r in rows(HERE/filename):
        case=(r["危险"],r["站位"],r["火力"])
        k=r["身份"],int(r["等级"]),int(r["保留主动作和专注"]),case
        front=float(r["独立护持交付"])
        data[k]=float(r["综合任务达成"]),front
    from itertools import product
    cases=list(product(("箭阵","光耀"),("集中","分散"),("齐射","集火")))
    comparison={}
    for cls in CLASSES:
        for lv in range(1,21):
            for case in cases:
                alternatives=sorted(data[z,lv,1,case][1] for z in CLASSES if z!=cls)
                comparison[cls,lv,case]=max(alternatives[-2],data["Bard",lv,1,case][1],data["Ref",lv,1,case][1])
    for key,cls in SUBJECTS.items():
        for lv in range(1,21):
            t=tier(lv);lo,hi=TIER_LEVELS[t-1];residual=[]
            for case in cases:
                x,b,h=(data[z,lv,0,case][0] for z in (key,"Ref","Bard"))
                # Equal party shells; within each, the alternative operator can attend half the time.
                value=(2*(x-b)+max(x,b)-b+max(x,h)-max(b,h))/4
                aggregate[key,t]+=.08*100*value/(8*(hi-lo+1))
                residual.append(100*(data[key,lv,1,case][1]-comparison[cls,lv,case]))
            gate[key,lv]=guard_margin(residual)
    return aggregate,gate


def build():
    original=existing();measure,contributions=totals();gate=eligibility()
    loose=eligibility(.8,False);strict=eligibility(1.2,False)
    receipts=[json.loads((HERE/f"field-run-{kind}.json").read_text("utf-8")) for kind in ("main","repeat")]
    if not all(receipts[0][k]==receipts[1][k] for k in ("人物输入","物理模型")) or receipts[0]["种子"]==receipts[1]["种子"]:
        raise ValueError("两次物理复核需要相同机制和独立骰流")
    second_ward,second_witness=repeat_ward("ward-repeat.csv.gz")
    second_gate=eligibility(1.,False,second_witness)
    assert len(original)==len(measure)==len(gate)==len(SUBJECTS)*4
    def points(old=False):
        return [(k,t,base if old else measure[k,t][2]["中心"],g) for (k,t),(g,base) in original.items() if scope(k)=="官方子职"]
    data=points();raw_data=points(True);model,anchors=fit(data)
    json_classes=lambda d:json.dumps({c:round(v,7) for c,v in sorted(d.items())},ensure_ascii=False,separators=(",",":"))
    write("anchors.csv","Tier 原参照档 独立职业数 各职业中位数的中位数 各职业原始参照".split(),
          [[t,g,n,x,json_classes(d)] for t,g,n,x,d in sorted(anchors,key=lambda r:(r[0],INDEX[r[1]]))])
    write("conversion.csv","Tier 原始净增中心pp 档序中心 每pp档序斜率".split(),[(t,*model[t]) for t in TIERS])
    bands=[]
    for t,(x0,y0,slope) in model.items():
        supported={g for ti,g,n,x,d in anchors if ti==t}
        for i,g in enumerate(GRADES):
            bands.append([t,g,STEP*i,STEP*(i+1),x0+(i-y0)/slope,
                          "跨职业参照" if g in supported else "该阶缺少两种职业作为直接档心参照"])
    write("bands.csv","Tier 档位 刻度下界 刻度上界 未限档时所需净增pp 本阶证据".split(),bands)
    hold={};folds=[];diagnostics=[];variants=defaultdict(list)
    for cls in CLASSES:
        # No base, subclass, or tier of the held-out chassis participates in either calibration.
        before,_=fit([p for p in raw_data if SUBJECTS[p[0]]!=cls])
        after,_=fit([p for p in data if SUBJECTS[p[0]]!=cls])
        for t in TIERS:folds.append([cls,t,*before[t],*after[t]])
        for key,t,q,g in data:
            if SUBJECTS[key]!=cls:continue
            cap=gate[key,t][0];old=original[key,t][1]
            old_letter=project(old,before[t],"S++")[2]
            ungated=project(q,after[t],"S++")[2];_,held,letter=project(q,after[t],cap)
            hold[key,t]=(held,letter)
            for method,v in (("旧三日",old_letter),("旧三日与同一资格",project(old,before[t],cap)[2]),("扩展任务",ungated),("扩展任务与资格",letter)):
                variants[method,t].append((g,v))
            diagnostics.append([key,t,cls,g,old_letter,ungated,held,letter])
    write("holdout.csv","身份 Tier 留出的整个职业 原综合候选 旧三日预测 扩展未限档预测 整职留出定档分 整职留出档".split(),diagnostics)
    write("folds.csv","留出职业 Tier 旧净增中心 旧档序中心 旧斜率 新净增中心 新档序中心 新斜率".split(),folds)
    write("validation.csv","模型 Tier 第一方数 完全同档 相差至多一档 平均相差档数".split(),
          [[k,t,*check_metrics(values)] for (k,t),values in variants.items()])
    results=[];component_rows=[];sensitivity=[]
    for (key,t),(old_grade,base) in original.items():
        mixed,bard,styles=measure[key,t];q=styles["中心"];cap,reasons,joint=gate[key,t]
        before,score,letter=project(q,model[t],cap)
        second=q-mean(contributions[key,t][WARD][:2])+second_ward[key,t]
        _,rep_score,rep_grade=project(second,model[t],second_gate[key,t][0])
        exposures={n:project(v,model[t],cap) for n,v in styles.items()}
        for label,v in styles.items():
            sensitivity.append([key,t,label,v,exposures[label][1],exposures[label][2]])
        limits=[x[1] for x in exposures.values()]
        sensitivity.append([key,t,"守闸独立复投",second,rep_score,rep_grade])
        for title,trial_gate in (("资格强度80%",loose),("资格强度120%",strict)):
            variant=project(q,model[t],trial_gate[key,t][0]);sensitivity.append([key,t,title,q,variant[1],variant[2]])
        withheld,holdgrade=hold.get((key,t),("",""))
        label_change=INDEX[letter]-INDEX[old_grade]
        results.append([key,scope(key),CLASSES[SUBJECTS[key]],name(key),t,old_grade,base,mixed,bard,q,q-base,
                       before,cap,score,letter,label_change,min(limits),max(limits),withheld,holdgrade,
                       " / ".join(reasons) or "尚无达到覆盖要求的高档见证",joint,second,rep_score,rep_grade])
        for f,vals in contributions[key,t].items():component_rows.append([key,t,f,vals[0],vals[1],mean(vals[:2])])
    write("scores.csv","身份 范围 职业 名称 Tier 原综合档 原三日净增pp 扩展混合pp 扩展诗人pp 扩展净增pp 相对原三日pp 未限档刻度 资格上限 综合定档分 新档 相对旧档 桌风最低分 桌风最高分 留职分 留职档 高档见证 同级可并行双证 独立扩展净增pp 独立复投定档分 复投档".split(),results)
    write("components.csv.gz","身份 Tier 任务 加权混合pp 加权诗人pp 对扩展分的贡献pp".split(),component_rows)
    write("sensitivity.csv.gz","身份 Tier 条件 扩展净增pp 综合定档分 新档".split(),sensitivity)
    print("综合定档",len(results),"第一方整职留出",len(diagnostics),"四阶斜率",model)


if __name__=="__main__":build()
