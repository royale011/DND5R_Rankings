"""发布全部第一方个体，以及按项目规则独立列出的三个EGW对照。"""
import argparse,csv,gzip,hashlib,io,json,re,statistics
from collections import Counter,defaultdict
from fractions import Fraction as F
from pathlib import Path
from sourcebook import HERE,BASE,ROOT,SUBS,CLASSES,write as evidence_csv,read,feature_name,groups,PARTS,js,all_features
from registry import NOTES,RULES
from seat_verdicts import VERDICTS
from trial import AXES
from named_cases import cases
from common import DPR,band
from measure import BANDS
from functools import lru_cache
from revisions import current,receipt
from decimal import Decimal
from seat_score import SCORE_COLUMN,grade_with_score,weighted_score,composite_label,supplementary_panel

DAMAGE=("近距持续","远程持续","近距爆发","远程爆发","近距范围","远程范围")
SHELLS=("混合队","同阶诗人队")
GROUPS=("官方子职","EGW对照")
OUTPUT=HERE

def write(name,headers,rows):evidence_csv(OUTPUT/name,headers,rows)

def slug(s):
    return re.sub(r"[^a-z0-9]+","-",s.name.lower()).strip("-")+"-"+s.source.lower()
def brief(s):return s.cn if s.source not in ("EGW",) or "EGW" in s.cn else s.cn+"（EGW）"
def val(x):return float(F(x))
def pct(x,signed=False):
    number=val(x)
    precision=".2g" if 0<abs(number)<.005 else ".2f"
    return format(number,("+" if signed else "")+precision)
def fsafe(text):return str(text).replace("|","／").replace("\n"," ")

@lru_cache(None)
def lexicon():
    names={}
    for src,f in js("spells/index.json").items():
        for r in js("spells/"+f,True).get("spell",[]):
            english=r.get("ENG_name")
            if english and r["name"]!=english and (english not in names or src in ("XPHB","AU","WoW")):names[english]=r["name"]
    for s in SUBS.values():
        for lv,r in s.features:
            n=feature_name(s,r,lv)
            if n!=r["name"]:names.setdefault(r["name"],n)
    pattern=re.compile(r"(?<![A-Za-z])(?:"+"|".join(re.escape(n) for n in sorted(names,key=len,reverse=True))+r")(?![A-Za-z])")
    return names,pattern
def local(expression):
    names,pattern=lexicon()
    return pattern.sub(lambda m:names[m[0]],fsafe(expression))
def md(where,text):
    p=OUTPUT/where;p.parent.mkdir(parents=True,exist_ok=True);raw=("\n".join(text).strip().replace("；","。")+"\n").encode("utf-8")
    if not p.exists() or p.read_bytes()!=raw:p.write_bytes(raw)
def compact(name,fields,rows):
    p=OUTPUT/name
    with p.open("wb") as bf,gzip.GzipFile(fileobj=bf,mode="wb",filename="",mtime=0,compresslevel=6) as gz:
        with io.TextIOWrapper(gz,encoding="utf-8-sig",newline="") as f:
            w=csv.DictWriter(f,fields,lineterminator="\n");w.writeheader();w.writerows(rows)
def read_parts(key,kind):
    s=SUBS[key];stem=hashlib.sha256(key.encode()).hexdigest()[:12]
    p=PARTS/s.cls/(stem+"-"+kind+".csv")
    if not p.is_file():raise ValueError(("该身份尚未实测",key,kind))
    return read(p)
def sample_type(s):return GROUPS[s.source=="EGW"]

def publish():
    if set(VERDICTS)!=set(SUBS) or set(NOTES)!=set(SUBS):raise ValueError("来源未逐户判读")
    versions=[]
    for key in SUBS:
        for kind in ("aspects","days"):
            if not current(key,kind):raise ValueError(("计算输入或输出改变",key,kind))
            versions.append([key,kind,json.loads(receipt(key,kind).read_text("utf-8"))["model"]])
    write("revision-index.csv","身份 类型 输入指纹".split(),versions)
    base={(r["职业"],int(r["Tier"]),r["分项"]):r for r in read(BASE/"base-scores.csv")}
    base_over={(r["职业"],int(r["Tier"])):r for r in read(BASE/"overall-candidates.csv")}
    formal={(r["身份"],int(r["Tier"]),r["分项"]):r for r in read(DPR/"tiers.csv")}
    src={r["身份"]:r for r in read(HERE/"sources.csv")}
    case_map=defaultdict(list)
    for r in cases():case_map[r[0]].append(r)
    allrows=[];seatrows=[];raws=defaultdict(list);index=defaultdict(list)
    for key,s in SUBS.items():
        cn=CLASSES[s.cls];label=brief(s);topic=sample_type(s)
        fields=read_parts(key,"aspects")
        if len(fields)!=44:raise ValueError((key,len(fields)))
        by={(int(r["Tier"]),r["分项"]):r for r in fields}
        for k in ("checks","witnesses","days","decisions","level-days"):raws[k].extend(read_parts(key,k))
        days={(int(r["Tier"]),r["队伍"],int(r["战斗%"]),int(r["余位"]),r["日程"]):r for r in read_parts(key,"days")}
        proof={(int(r["Tier"]),r["分项"]):r for r in read_parts(key,"witnesses")}
        class_page="../../../../"+src[key]["中文核对页"]
        chm=("[同版中文原文]("+class_page+") · ") if src[key]["中文核对页"] else "本地 CHM 尚缺该篇同版中文全文。"
        lines=[f"# {label} · {cn}四阶差量","","对应 "+s.source+"。"+chm+"[英文子职源对象](../../../../5etools-src/data/class/class-"+s.file_class+".json) · [无子职基线](../../base-class-trial/sheets/"+s.cls+".md) · [本职业对照](../classes/"+s.cls+".md)","",
               "每格依次给出子职实值、显示档以及相对底盘的差。六项 DPR 的单位是有效削血百分比，其他十一项使用共同题缺口补足分。相等格保留该项的实际读数。具名条件沿用至后续仍有相同资格的等级，原有底盘的具名路线可从本职单页按实际取得方式查回。","","| 分项 | T1 | T2 | T3 | T4 |","|---|---:|---:|---:|---:|"]
        data={}
        for ax in (*DAMAGE,*AXES):
            cells=[]
            for t in range(1,5):
                parent=base[cn,t,ax]
                if ax in DAMAGE:
                    row=formal[key,t,ax];v=row["查档用未舍入%"];g=row["DPR评级"];old=parent["实值"];pg=parent["试读档"];ex=row["条件EX见证"]
                    state="正式DPR差量" if F(v)!=F(old) else "正式DPR同值"
                    unit="有效削血%"
                else:
                    row=by[t,ax];v=row["子职实值"];g=row["子职试读"];old=row["底盘实值"];pg=row["底盘试读"];state=row["核算状态"];unit="缺口补足分"
                    relevant=[x for x in case_map[key] if x[2]==ax and x[-1].startswith("条件") and "EX" in x[-1] and x[1]<=(4,10,16,20)[t-1]]
                    ex=" / ".join(dict.fromkeys(x[-1] for x in relevant))
                delta=F(v)-F(old);data[t,ax]=(delta,g,pg)
                cells.append(f"{pct(v)} {g}"+(f" ({pct(delta,signed=True)})" if delta else " ＝")+("〔条件EX〕" if ex else ""))
                allrows.append([key,topic,cn,label,s.source,t,ax,unit,old,v,str(delta),pg,g,state,ex,
                                f"{val(old):.8f}",f"{val(v):.8f}",f"{float(delta):.8f}"])
            lines.append("| "+ax+" | "+" | ".join(cells)+" |")
        track,judgment=VERDICTS[key];grades=[]
        lines+=["","## 综合席位候选","",judgment,"","底盘和子职的原候选均附三日席位净增，混合队和同阶诗人队各占一半，单位为百分点。三日版单列扩展任务后的综合定档分，每档 5 分。[最终综合总表](../../tier-adventure-days/field-trial/index.md) · [只换冒险日的总表](../../tier-adventure-days/trial/index.md) · [三日版校准](../../overall-score-trial/index.md)","","| Tier | 底盘→子职（原候选与席位净增） | 三日版档（综合定档分） | 混合队相对底盘 | 诗人队相对底盘 | 子职对两队普通替补 | 该阶最明显的数值差 |","|---|---:|---:|---:|---:|---:|---|"]
        sensitivity_examples=[]
        for t in range(1,5):
            parent=base_over[cn,t]
            b=parent["综合候选"];g=b if track[t-1]=="=" else track[t-1]
            def day(sh,col,w=60,rich=1):
                return statistics.mean(float(r[col]) for (ti,party,weight,level,_),r in days.items() if (ti,party,weight,level)==(t,sh,w,rich))
            m,sat=[day(sh,"相对底盘pp") for sh in SHELLS];m0,s0=[day(sh,"相对替补pp") for sh in SHELLS]
            score=weighted_score(m0,s0)
            parent_score=weighted_score(parent["混合净增pp"],parent["诗人队净增pp"])
            parent_label=grade_with_score(b,parent_score);label_with_score=grade_with_score(g,score)
            grades.append(label_with_score)
            diffs=sorted(((abs(data[t,a][0]),a,data[t,a][0]) for a in AXES),reverse=True)
            df=max(((abs(data[t,a][0]),a,data[t,a][0]) for a in DAMAGE))
            note="，".join(a+" "+pct(v,signed=True) for size,a,v in (diffs[0],df) if size) or "十七项同值"
            seatrows.append([key,topic,cn,label,t,b,g,m,sat,m0,s0,*(day(sh,"相对底盘pp",w) for sh in SHELLS for w in (40,75)),note,judgment,score])
            lines.append(f"| T{t} | {parent_label} → **{label_with_score}** | **{composite_label(key,t,g,score)}** | {m:+.2f} | {sat:+.2f} | {m0:+.2f}／{s0:+.2f} | {note} |")
            for shell in SHELLS:
                low,high=day(shell,"相对底盘pp",40),day(shell,"相对底盘pp",75)
                sensitivity_examples.append((abs(high-low),t,shell,low,high))
        spread,ti,shell,low,high=max(sensitivity_examples)
        if spread>=1:
            lines+=["",f"战斗目标改占 40% 或 75% 后，变化最大的是 T{ti} 的{shell}。子职比底盘多交付的全日结果分别为 {low:+.2f}、{high:+.2f} 个百分点；早上的用位方案已随权重重新选择。"]
        lines+=["","## 资源、时点与反例",""]
        for name,note in dict.fromkeys(NOTES[key]):
            choice=[(lv,r) for lv,r in all_features(key) if r["name"]==name];lv,r=choice[0]
            lines.append(f"- **{lv} 级 {feature_name(s,r,lv)}**。{note}")
        if case_map[key]:
            lines+=["","## 具名条件","","| 等级 | 任务 | 底盘／子职 | 单位与限制 |","|---:|---|---:|---|"]
            for _,lv,_,task,a,b,unit,remarks,cert in case_map[key]:
                pair=(f"{100*val(a):.2f}%／{100*val(b):.2f}%" if "概率" in unit else f"{pct(a)}／{pct(b)}")
                lines.append(f"| {lv} | {task} | {pair} | {unit}。{remarks} {cert} |")
        if proof:
            candidates=sorted(proof.items(),key=lambda x:abs(F(x[1]["子职成功率"])-F(x[1]["底盘成功率"])),reverse=True)
            lines+=["","## 可复查的具体结果",""]
            picked=set()
            for (t,ax),r in candidates:
                if ax in picked:continue
                picked.add(ax)
                lines.append(f"- T{t} {ax}，{r['等级']} 级、{r['准备']}、{r['配发']}。单个子题从 {100*val(r['底盘成功率']):.2f}% 到 {100*val(r['子职成功率']):.2f}%。实际路线为{local(r['子职实际用途'])}。")
                if len(picked)==3:break
        lines+=["","[正式DPR逐级依据](../../dpr-class-matrix/official/levels.csv) · [共同题和权重](../../base-class-trial/protocol.md) · [子职逐级差量](../level-changes.csv.gz) · [同日条件](../seat-scenarios.csv.gz)"]
        lines+=supplementary_panel(key)
        md("reviews/"+slug(s)+".md",lines)
        index[s.cls].append((topic,label,slug(s),grades))
    write("tiers.csv","身份 范围 职业 子职 来源 Tier 分项 单位 底盘实值 子职实值 差量 底盘档 子职档 记录类型 条件EX 底盘数值显示 子职数值显示 差量显示".split(),allrows)
    write("overall.csv",[*"身份 范围 职业 子职 Tier 底盘候选 子职候选 混合相对底盘pp 诗人相对底盘pp 混合相对替补pp 诗人相对替补pp 混合40 混合75 诗人40 诗人75 本阶段差异 席位判断".split(),SCORE_COLUMN],seatrows)
    for k,fn in (("checks","level-changes"),("witnesses","ability-witnesses"),("days","seat-scenarios"),("decisions","daily-plans"),("level-days","daily-levels")):
        raw=raws[k];compact(fn+".csv.gz",list(raw[0]),raw)
    for cls,entries in index.items():
        lines=[f"# {CLASSES[cls]} · 官方子职四阶","","括号内为完整席位相对普通替补的两队等权总分。[本职底盘](../../base-class-trial/sheets/"+cls+".md) · [全职业入口](../index.md) · [最终综合总表](../../tier-adventure-days/field-trial/index.md) · [只换冒险日的总表](../../tier-adventure-days/trial/index.md) · [三日版总表](../../overall-score-trial/index.md) · [原三日净增排序](../weighted-overall-preview.md)","","| 来源范围 | 子职 | T1 | T2 | T3 | T4 |","|---|---|---:|---:|---:|---:|"]
        for typ,n,file,grades in entries:lines.append("| "+typ+" | ["+n+"](../reviews/"+file+".md) | "+" | ".join(grades)+" |")
        md("classes/"+cls+".md",lines)
    distribution(allrows)
    md("index.md",["# 官方子职与底盘的四阶差量","","第一方与 EGW 对照分开统计。每张卡有十七个分项、四阶综合候选、同队替补对照、具名资源与支付条件。功能档线沿用试读版本。","","| 职业 | 第一方子职 | EGW 对照 |","|---|---:|---:|",
        *[f"| [{CLASSES[c]}](classes/{c}.md) | {sum(x[0]==GROUPS[0] for x in index[c])} | {sum(x[0]==GROUPS[1] for x in index[c])} |" for c in CLASSES],"",
        "[最终综合总表](../tier-adventure-days/field-trial/index.md) · [只换冒险日的总表](../tier-adventure-days/trial/index.md) · [三日版总表](../overall-score-trial/index.md) · [三日净增排序](weighted-overall-preview.md) · [本轮结论](../2026-11-30-official-subclass-deltas.md) · [全部原值与差量](tiers.csv) · [综合候选](overall.csv) · [第一方分布](functional-distribution.csv) · [具名测试](named-cases.csv)",
        "","[来源及版本](sources.csv) · [特性指纹](features.csv) · [法表与使用资格](spells.csv) · [逐级功能差量](level-changes.csv.gz) · [决策与余量](daily-plans.csv.gz)"])
    weighted_preview()
    print(len(allrows),len(seatrows),len(SUBS),"个独立身份")


def weighted_preview():
    base_rows=read(BASE/"overall-candidates.csv")
    bases={(r["职业"],int(r["Tier"])):r for r in base_rows}
    official={s.key for s in SUBS.values() if sample_type(s)==GROUPS[0]}
    sub_rows=[r for r in read(OUTPUT/"overall.csv") if r["范围"]==GROUPS[0]]
    subs={(r["身份"],int(r["Tier"])):r for r in sub_rows}
    tiers=range(1,5)
    if len(bases)!=len(base_rows) or set(bases)!={(cn,t) for cn in CLASSES.values() for t in tiers}:
        raise ValueError("基础职业或阶段有重复、缺项")
    if len(subs)!=len(sub_rows) or set(subs)!={(key,t) for key in official for t in tiers}:
        raise ValueError("第一方子职或阶段有重复、缺项")

    def score(row,mixed,bard):
        value=weighted_score(row[mixed],row[bard])
        if SCORE_COLUMN in row and Decimal(row[SCORE_COLUMN])!=value:
            raise ValueError(("记录的总分与两队净增不一致",row.get("身份",row["职业"]),row["Tier"]))
        return value

    lines=[
        "# 四阶综合评级与加权总分（临时报告）","","[查看按新综合定档分排序的四阶总表](../overall-score-trial/index.md)。本表保留按原三日席位净增排序的口径。","",
        "**加权总分 = 50% × 混合队席位净增 + 50% × 同阶诗人队席位净增。** 每队比较完整角色与相同装备的普通替补，1 分表示整队任务达成比替补多 1 个百分点。两队各自对追缴、护送、撤回三种日程等权，沿用战斗 60%、战斗外 40%、中心装备、余一枚可用位的设置。","",
        "字母沿用现有四阶综合试评，其中也考虑三日题面以外的职责与具名能力。同分的角色可以有不同字母。括号显示四位小数，排序和并列使用保留到小数点后九位的总分。[共同日程](../base-class-trial/protocol.md) · [底盘原值](../base-class-trial/overall-candidates.csv) · [子职原值](overall.csv)","",
        "## 第一部分 · 13 个基础职业","",
        "| 职业（按英文名） | T1（1–4 级） | T2（5–10 级） | T3（11–16 级） | T4（17–20 级） |",
        "|---|---:|---:|---:|---:|",
    ]
    for english,cn in sorted(CLASSES.items()):
        cells=[]
        for t in tiers:
            row=bases[cn,t]
            cells.append(grade_with_score(row["综合候选"],score(row,"混合净增pp","诗人队净增pp")))
        lines.append(f"| [{cn} {english}](../base-class-trial/sheets/{english}.md) | "+" | ".join(cells)+" |")

    comparisons="、".join(f"[{s.cn.removesuffix('（EGW）')}](reviews/{slug(s)}.md)"
                         for s in SUBS.values() if sample_type(s)==GROUPS[1])
    lines+=["","## 第二部分 · 官方子职分阶排序","",
            f"每阶比较 {len(official)} 个第一方子职。按总分从高到低排列，同分共用名次，同分行按英文职业、子职和来源标识排列。EGW 的{comparisons}另列对照。","",
            "[T1](#t1) · [T2](#t2) · [T3](#t3) · [T4](#t4)"]
    for t in tiers:
        scores={key:score(subs[key,t],"混合相对替补pp","诗人相对替补pp") for key in official}
        ordered=sorted(official,key=lambda key:(-scores[key],key.casefold()))
        values=scores.values()
        grades_by_score=defaultdict(set)
        for key,value in scores.items():
            grades_by_score[value].add(subs[key,t]["子职候选"])
        split_grades=sum(len(grades)>1 for grades in grades_by_score.values())
        lines+=["",f"### T{t}","",
                f"总分范围 {min(values):.4f}–{max(values):.4f}，中位数 {statistics.median(values):.4f}。共有 {len(grades_by_score)} 个不同总分，其中 {split_grades} 个分数对应两个或更多现有综合档。","",
                "| 名次 | 职业 | 子职（来源） | 综合评级（加权总分） | 混合队净增 | 同阶诗人队净增 |",
                "|---:|---|---|---:|---:|---:|"]
        previous=None
        for position,key in enumerate(ordered,1):
            r=subs[key,t];s=SUBS[key];v=scores[key]
            if v!=previous:
                rank=position;previous=v
            label=grade_with_score(r["子职候选"],v)
            mixed=Decimal(r["混合相对替补pp"]);bard=Decimal(r["诗人相对替补pp"])
            lines.append(f"| {rank} | {r['职业']} | [{r['子职']}（{s.source}）](reviews/{slug(s)}.md) | {label} | {mixed:.4f} | {bard:.4f} |")
    md("weighted-overall-preview.md",lines)

def distribution(rows):
    out=[]
    for t in range(1,5):
        for ax in AXES:
            data=[r for r in rows if r[1]==GROUPS[0] and r[5]==t and r[6]==ax];vals=sorted(F(r[9]) for r in data)
            by=defaultdict(list)
            for r in data:by[r[2]].append(F(r[9]))
            equal=statistics.mean(statistics.mean(v) for v in by.values())
            counts=Counter(r[12] for r in data);kinds=Counter(r[13] for r in data)
            order=sorted(((b-a,a,b) for a,b in zip(vals,vals[1:]) if a!=b),reverse=True)
            edges=[(g,sum(abs(v-low)<=F(1,2) for v in vals)) for g,low in BANDS]
            out.append([t,ax,len(vals),len(set(vals)),sum(F(r[10])==0 for r in data),kinds["引用底盘"],kinds["同题复核同值"],
                        vals[0],statistics.median(vals),vals[-1],equal,json.dumps(counts,ensure_ascii=False),
                        " / ".join(f"{float(a):.3f}–{float(b):.3f}" for gap,a,b in order[:3]),
                        " / ".join(f"{g} {n}" for g,n in edges if n),
                        *(f"{float(x):.6f}" for x in (vals[0],statistics.median(vals),vals[-1],equal))])
    write("functional-distribution.csv","Tier 分项 第一方样本 独立数值 与底盘同值 直接继承 复核同值 最低 中位 最高 十三职业等权均值 试读分布 最大三个间隙 旧档线半分内样本数 最低显示 中位显示 最高显示 职业等权显示".split(),out)

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--out",type=Path,default=HERE)
    parser.add_argument("--weighted-report-only",action="store_true",help="从已发布的两张席位表重建临时报告")
    args=parser.parse_args();OUTPUT=args.out.resolve();OUTPUT.mkdir(parents=True,exist_ok=True)
    if args.weighted_report_only:weighted_preview()
    else:publish()
