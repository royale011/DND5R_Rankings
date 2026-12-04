"""换入实测冒险日，分离换题、资格与重标定的影响。"""
from collections import Counter,defaultdict
from functools import cache
from pathlib import Path
from statistics import mean,median,stdev
import csv
import gzip
import io
import json
import math
import sys

HERE=Path(__file__).resolve().parent
NOTES=HERE.parents[1]
PREVIOUS=NOTES/"overall-score-trial"
sys.path.insert(0,str(PREVIOUS))
from shared import ROOT,BASE,SUB,SUBS,SUBJECTS as ARCHIVE,CLASSES,SHELLS,TIERS,rows,scope,name,TIER_LEVELS,tier
from calibrate import GRADES,INDEX,fit,project
from missions import OLD,INIT,SAVE,CRITICAL,functions
from panels import AXES
from dpr.resource_matrix.subclasses.catalog import catalog

CURRENT_KEYS={s.key for s in catalog()}
SUBJECTS={k:c for k,c in ARCHIVE.items() if k in CLASSES or k in CURRENT_KEYS}

CACHE=ROOT/"tmp/tier-adventure-days"
CARDS=json.loads((HERE.parent/"cards.json").read_text("utf8"))["cards"]
POLICIES=("常规分工","及早投入","保留资源并换岗","争取休整并换岗")
EXTRA_NAMES=("四级银龙考验","九级琥珀神庙","十二级远域遗留问题","二十级九狱契约")
HOLD_LEVELS=(4,9,12,20)
THEMES=(("争夺／撤离","救援／解题","交涉／调查","争夺／撤离","纵深攻坚"),
        ("争夺／撤离","纵深攻坚","交涉／调查","救援／解题","纵深攻坚"),
        ("争夺／撤离","救援／解题","交涉／调查","救援／解题","纵深攻坚"),
        ("救援／解题","交涉／调查","争夺／撤离","纵深攻坚","终局联合"))
DUAL="第二个独立岗位"
CONTROL=(AXES[2],AXES[3])
SOURCE_GROUP={k:"Tyranny of Dragons" for k in ("hotdq","rot")}
SOURCE_GROUP.update({k:"Tales from the Yawning Portal" for k in ("tftyp-tfof","tftyp-dit","tftyp-atg")})

def csv_out(filename,fields,data):
    buf=io.StringIO(newline="")
    w=csv.writer(buf,lineterminator="\n");w.writerow(fields);w.writerows(data)
    raw=buf.getvalue().encode("utf-8-sig")
    if filename.endswith(".gz"):raw=gzip.compress(raw,mtime=0,compresslevel=6)
    dest=HERE/filename
    if not dest.exists() or dest.read_bytes()!=raw:dest.write_bytes(raw)


def read_run(tag):
    directory=CACHE/"final"/tag
    if (directory/"in-progress.json").exists():raise ValueError(f"{tag} 尚未完成")
    receipt=json.loads((directory/"run.json").read_text("utf8"));run={}
    for lv in range(1,21):
        file=json.loads(gzip.decompress((directory/f"level-{lv}.json.gz").read_bytes()))
        assert file["seed"]==receipt["params"]["seed"] and file["n"]==receipt["params"]["n"]
        for r in file["rows"]:
            key=r["key"],r["lv"],r["day"],r["shell"]
            assert key not in run and len(r["means"])==13
            run[key]=r
    assert len(run)==(len(SUBJECTS)+1)*104*2
    return run,receipt


def evidence_data():
    fixed=defaultdict(list)
    for r in rows(PREVIOUS/"residual-levels.csv.gz"):
        label=r["残差检验"]
        if r["身份"] in SUBJECTS and label not in (DUAL,*CONTROL):
            fixed[r["身份"],int(r["等级"])].append((label,float(r["覆盖约束后的差pp"]),float(r["需超替代pp"])))
    get=functions()
    @cache
    def benchmark(cls,lv,axis,case):
        return sorted((get(k,lv,axis,case)[0] for k in CLASSES if k!=cls),reverse=True)[1]
    controls={}
    for k,cls in SUBJECTS.items():
        for lv in range(1,21):
            for label in CONTROL:
                physical=[]
                for case in "ABCD":
                    x,b,h=get(k,lv,label,case)
                    physical.append(100*(x-max(b,h,benchmark(cls,lv,label,case))))
                controls[k,lv,label]=sorted(physical,reverse=True)[1]
    return fixed,controls


def gates(source, fixed, controls, *, export=False, factor=1):
    numerical=[];levels=defaultdict(list)
    @cache
    def alt(cls,lv,d,s):
        return sorted((source[k,lv,d,s][0] for k in CLASSES if k!=cls),reverse=True)[1]
    for k,cls in SUBJECTS.items():
        for lv in range(1,21):
            t=tier(lv);ratings=list(fixed[k,lv]);dual=[];ctrl=[]
            for d in range(5*(t-1),5*t):
                tag=CARDS[d]["tags"]
                if "双岗" in tag:
                    margins=[]
                    for s in range(2):
                        # Gains in the whole receipt and the two independently
                        # billed jobs must coexist on the same sampled day.
                        total,j1,j2,both=source[k,lv,d,s]
                        margins.append(total-alt(cls,lv,d,s) if total>=25*factor and min(j1,j2,both)>1e-8 else 0.)
                    dual.append(min(margins))
                if "控反" in tag:ctrl.append(source[k,lv,d,1][0])
            assert len(dual)==3 and len(ctrl)==2
            strength=sorted(dual,reverse=True)[1]
            ratings.append((DUAL,strength,10))
            for label in CONTROL:
                # 20pp in two stand-alone tasks plus a 10pp mean in the two
                # jointly resourced field trials, with positive gains in both.
                support=min(controls[k,lv,label],2*mean(ctrl)) if min(ctrl)>0 else 0.
                ratings.append((label,support,20))
            for label,value,cut in ratings:
                if value+1e-10>=factor*cut:levels[k,t,label].append(lv)
                if export and label in (DUAL,*CONTROL):numerical.append((k,lv,t,label,*dual,*ctrl,value,cut))
    if export:csv_out("retested-gates.csv.gz",["身份","等级","Tier","资格","双岗1超替代pp","双岗2超替代pp","双岗3超替代pp","控反1诗人队pp","控反2诗人队pp","实际资格值","门槛"],numerical)
    result={}
    for k in SUBJECTS:
        for t,(lo,hi) in enumerate(TIER_LEVELS,1):
            minimum=(hi-lo+1)//2+1
            hits={label:lv for (who,tt,label),lv in levels.items() if (who,tt)==(k,t) and len(lv)>=minimum}
            joint="同回合双重见证" in hits
            passed=[x for x in hits if x!="同回合双重见证"]
            highest="S++" if joint and "常态伤害" in hits and any(x in hits for x in (INIT,SAVE,CRITICAL)) else "S+" if passed else "S"
            result[k,t]=(highest,passed,joint)
    if export:
        csv_out("eligibility.csv",["身份","Tier","高档资格","覆盖等级","阶段等级数"],
                ((k,t,label,",".join(map(str,lv)),TIER_LEVELS[t-1][1]-TIER_LEVELS[t-1][0]+1) for (k,t,label),lv in sorted(levels.items())))
    return result


def day_facts(run):
    out={}
    for (k,lv,d,s),r in run.items():
        if k=="Ref":continue
        ref=run["Ref",lv,d,s]
        assert abs(r["gain"]-(r["means"][0]-ref["means"][0]))<1e-10
        out[k,lv,d,s]=tuple(100*(r["means"][i]-ref["means"][i]) for i in (0,3,4,5))
    return out


def scenarios(facts):
    by=defaultdict(list)
    for (k,lv,d,s),v in facts.items():
        by[k,tier(lv),d,s].append(v[0])
    return {k:mean(v) for k,v in by.items()}


def run():
    raw_a,ra=read_run("measured");raw_b,rb=read_run("repeat")
    assert ra["params"]["seed"]!=rb["params"]["seed"] and ra["inputs"]==rb["inputs"] and ra["params"]["n"]==rb["params"]["n"]
    for key in ("actors.mjs","actions.mjs","combat.mjs","scenes.mjs","high.mjs","roll.mjs","world.json.gz"):
        assert ra[key]==rb[key],key
    a,b=day_facts(raw_a),day_facts(raw_b)
    center={key:tuple((u+v)/2 for u,v in zip(val,b[key])) for key,val in a.items()}
    day_rows=[]
    for (k,lv,d,s),gain in sorted(center.items()):
        k0=k,lv,d,s;x=raw_a[k0];y=raw_b[k0];ref=raw_a["Ref",lv,d,s];peer=raw_b["Ref",lv,d,s]
        assert x["policy"]==y["policy"],k0
        label=(CARDS[d]["name"] if d<20 else EXTRA_NAMES[d-20])
        metrics=[(v+w)/2 for v,w in zip(x["means"],y["means"])]
        day_rows.append([k,lv,tier(lv),label,"中心" if d<20 else "外部对照",SHELLS[s],POLICIES[x["policy"]],
                         100*metrics[0],50*(ref["means"][0]+peer["means"][0]),*gain,100*metrics[1],100*metrics[2],
                         metrics[6],metrics[7],metrics[8],metrics[10],metrics[11],metrics[12],a[k0][0],b[k0][0],
                         50*math.hypot(x["se"],y["se"])])
    csv_out("day-levels.csv.gz",["身份","等级","Tier","任务","用途","队伍","预选分工","本队交付%","替补交付%","席位净增pp",
        "第一岗位净增pp","第二岗位净增pp","两岗联合净增pp","遭遇交付%","战外或联合交付%","平均短休数","本席法术和物品付款次数",
        "本席动作如潮次数","已拆半位面均数","曾到50HP比例","成功放逐比例","第一批净增pp","第二批净增pp","抽样标准误参照pp"],day_rows)
    del day_rows
    base={(r["身份"],int(r["Tier"])):r for r in rows(PREVIOUS/"scores.csv") if r["身份"] in SUBJECTS}
    extra=defaultdict(lambda:[0.,0.])
    for r in rows(PREVIOUS/"components.csv.gz"):
        if r["任务"]==OLD or r["身份"] not in SUBJECTS:continue
        item=extra[r["身份"],int(r["Tier"])]
        for s,col in enumerate(("加权混合pp","加权诗人pp")):item[s]+=float(r[col])
    assert len(extra)==len(base)==len(SUBJECTS)*4==604
    orig_map={int(r["Tier"]):tuple(float(r[c]) for c in ("原始净增中心pp","档序中心","每pp档序斜率")) for r in rows(PREVIOUS/"conversion.csv")}
    day=scenarios(center);replicates=[scenarios(a),scenarios(b)]
    trials={};style_receipts={}
    for variant in ("rush","open"):
        other,style_receipts[variant]=read_run(variant);trials[variant]=scenarios(day_facts(other));del other
    def combine(table,k,t,days=None,share=.50):
        chosen=days or range((t-1)*5,t*5)
        return tuple(share*mean(table[k,t,d,s] for d in chosen)+2*(1-share)*extra[k,t][s] for s in range(2))
    resources=evidence_data()
    gate=gates(center,*resources,export=True)
    altgates=[gates(r,*resources) for r in (a,b)]
    qs={(k,t):mean(combine(day,k,t)) for k,t in base}
    data=[(k,t,q,base[k,t]["原综合档"]) for (k,t),q in qs.items() if scope(k)=="官方子职"]
    model,anchors=fit(data)
    csv_out("conversion.csv",["Tier","原始净增中心pp","档序中心","每pp档序斜率","上轮相应斜率"],
            ((t,*model[t],orig_map[t][2]) for t in TIERS))
    csv_out("anchors.csv",["Tier","参照档","独立底盘数","各职中位数的中位数","每个底盘中位数"],
            ((t,g,n,x,json.dumps(d,sort_keys=True)) for t,g,n,x,d in anchors))
    csv_out("bands.csv",["Tier","综合档","分数下界","分数上界","未限档所需净增pp","有两职档心"],
            ((t,g,5*i,5*(i+1),model[t][0]+(i-model[t][1])/model[t][2],any(a[:2]==(t,g) for a in anchors))
             for t in TIERS for i,g in enumerate(GRADES)))
    hold={};folds=[]
    for cls in CLASSES:
        fitted,_=fit([v for v in data if SUBJECTS[v[0]]!=cls])
        for t in TIERS:folds.append([cls,t,*fitted[t]])
        for key,t,q,grade in data:
            if SUBJECTS[key]==cls:hold[key,t]=project(q,fitted[t],gate[key,t][0])[1:]
    csv_out("folds.csv",["留出职业","Tier","净增中心pp","档序中心","斜率"],folds)
    receipts=[];sensitivity=[];distribution=defaultdict(Counter)
    for (k,t),old in base.items():
        q=qs[k,t];cap,tags,joint=gate[k,t];days=list(range(5*(t-1),5*t))
        raw,score,rank=project(q,model[t],cap)
        pure=project(q,orig_map[t],old["资格上限"]);fixed=project(q,orig_map[t],cap)
        mix,bar=combine(day,k,t);davg=[mean(day[k,t,d,s] for s in range(2)) for d in days]
        assert abs(q-(mean(davg)*.5+mean(extra[k,t])))<1e-8
        tests={}
        for i,d in enumerate(days):tests["去掉 "+CARDS[d]["name"]]=mean(combine(day,k,t,[x for x in days if x!=d]))
        for theme in set(THEMES[t-1]):
            tests["去题材 "+theme]=mean(combine(day,k,t,[d for i,d in enumerate(days) if THEMES[t-1][i]!=theme]))
        for v,title in (("rush","赶时与增援"),("open","宽裕窗口与供给")):tests[title]=mean(combine(trials[v],k,t))
        for w in (.35,.65):tests[f"整日占比{w:.0%}"]=mean(combine(day,k,t,share=w))
        tests["混合队单列"]=mix;tests["诗人队单列"]=bar
        tested={label:project(value,model[t],cap)[1:] for label,value in tests.items()}
        for lab,(v,g) in tested.items():sensitivity.append([k,t,lab,tests[lab],v,g])
        omitted=[v[1]!=rank for k0,v in tested.items() if k0.startswith("去掉 ")]
        scores=[tested[v][0] for v in ("赶时与增援","宽裕窗口与供给")]+[score]
        rr=[]
        for index,tab in enumerate(replicates):
            rq=mean(combine(tab,k,t));rr.append(project(rq,model[t],altgates[index][k,t][0])[1:])
        ho=hold.get((k,t),("",""))
        former=old["新档"];diff=INDEX[rank]-INDEX[former]
        receipts.append([k,scope(k),CLASSES[SUBJECTS[k]],name(k),t,rank,score,former,old["综合定档分"],diff,
                         mean(davg),float(old["原三日净增pp"]),q,float(old["扩展净增pp"]),mix,bar,
                         pure[2],pure[1],fixed[2],fixed[1],cap,"／".join(tags),*ho,
                         rr[0][0],rr[0][1],rr[1][0],rr[1][1],min(scores),max(scores),sum(omitted),
                         *davg,mean(day[k,t,19+t,s] for s in range(2))])
        if scope(k)=="官方子职":distribution[t][rank]+=1
    csv_out("scores.csv",["身份","范围","职业","名称","Tier","综合档","综合定档分","上轮档","上轮分","档差",
        "新五日净增pp","旧三日净增pp","新扩展净增pp","旧扩展净增pp","混合队净增pp","诗人队净增pp",
        "只换日程档","只换日程分","旧尺新资格档","旧尺新资格分","资格上限","高档见证","留职分","留职档",
        "甲批分","甲批档","乙批分","乙批档","桌风低分","桌风高分","撤单题跨档数",
        "A日pp","B日pp","C日pp","D日pp","E日pp","外部题净增pp"],receipts)
    csv_out("sensitivity.csv.gz",["身份","Tier","条件","净增pp","定档分","档位"],sensitivity)
    csv_out("distribution.csv",["Tier",*reversed(GRADES)],((t,*(distribution[t][g] for g in reversed(GRADES))) for t in TIERS))
    for label,rec in [("measured",ra),("repeat",rb),*style_receipts.items()]:
        (HERE/f"run-{label}.json").write_text(json.dumps(rec,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print("604个综合格、540个第一方排序格、",len(center),"个逐级题目与队伍对照。")

if __name__=="__main__":run()
