"""Rebuild the four head-to-head comparisons' three functional modules from exported outcomes."""
import argparse,gzip,json
from collections import defaultdict
from pathlib import Path
from statistics import mean
from library import HERE,read,write
from casting_book import base_subject
from parity_inputs import WORK
from model_scores import AXES,CASES,WEIGHTS,FIELDS,pair,samplepair,common_damage
from settings import fraction
from dpr.resource_matrix.model import tier,CN,LANES

EXPANDED=("Blood Hunter","Illrigger","Pugilist","Psion")
OFFICIAL=("Fighter","Ranger","Monk","Wizard","Sorcerer")
HEAD=["身份","本职","Tier","模块","混合队贡献pp","诗人队贡献pp","两队平均贡献pp","依据"]


def independent_duties(actor,ref,bard):
    totals=[0.,0.]
    def apply(weight,points):
        for j,v in enumerate(pair(*points)):totals[j]+=weight*v
    subjects=(actor,ref,bard)
    for i,axis in enumerate(AXES):
        for j,w in enumerate(CASES):
            apply(.5*WEIGHTS[axis]*w,[x["panel"][i][j] for x in subjects])
    for s in range(8):apply(.02/8,[x["ward"][2*s][0] for x in subjects])
    for job,weight in enumerate((.01,.005,.005)):
        for side in (0,1):
            for offset,share in ((0,.75),(2,.25)):
                apply(weight*share/2,[x["alarm"][job*8+side*4+offset] for x in subjects])
    for j in range(6):apply(.005/(2 if j<2 else 4),[x["civil"][j] for x in subjects])
    return totals


def calculate(folder,official_file):
    keys={base_subject(n).key:n for n in EXPANDED}
    if any(fraction(k,l) for k in (*keys,*OFFICIAL) for l in range(1,21)):
        raise ValueError("the standard comparison now needs a separate local scenario adjustment")
    daily={};fields={};controlled={}
    for r in read(folder/"measured-days.csv.gz"):
        k=r["身份"]
        if r["环境"]!="standard" or k not in {*keys,"Ref"}:continue
        ix=int(r["等级"]),r["日程"],r["队伍"],r["确认种子"]
        daily[k,ix]=(float(r["整日完成比例"]),float(r["同队净增pp"]))
    for r in read(folder/"measured-fields.csv.gz"):
        k=r["身份"]
        if r["环境"]!="standard" or k not in {*keys,"Ref","Bard@fixed"} or int(r["主动作与专注已占用"]):continue
        ix=int(r["等级"]),r["岗位"],int(r["现场"])
        fields[k,ix]=float(r["甲批达成率"]),float(r["乙批达成率"])
    with gzip.open(folder/"measured-controlled.jsonl.gz","rt",encoding="utf8") as f:
        for line in f:
            k,lv,r=json.loads(line)
            if k in {*keys,"Ref","Bard"}:controlled[k,lv]=r
    day_ids=defaultdict(list)
    for k,ix in daily:
        if k=="Ref":day_ids[ix[0],ix[2]].append(ix)
    periods=defaultdict(list)
    for k in keys:
        for lv in range(1,21):
            td=tier(lv)
            days=[]
            for shell in ("混合","诗人"):
                tests=day_ids[lv,shell]
                if len(tests)!=10:raise ValueError(("missing same-party day confirmations",lv,shell))
                gains=[]
                for ix in tests:
                    total,net=daily[k,ix];base=daily["Ref",ix][0];direct=100*(total-base)
                    if abs(net-direct)>1e-8:raise ValueError(("unpaired exported day",k,ix))
                    gains.append(direct)
                days.append(.5*mean(gains))
            roles=[0.,0.]
            for name,weight in FIELDS:
                for side in (0,1):
                    ix=lv,name,side
                    v=samplepair(fields[k,ix],fields["Ref",ix],fields["Bard@fixed",ix])
                    for i,x in enumerate(v):roles[i]+=.5*weight*x
            c=independent_duties(controlled[k,lv],controlled["Ref",lv],controlled["Bard",lv])
            for name,group in zip(("五日","十七岗位","控制题"),(days,roles,c),strict=True):periods[k,td,name].append(group)
    rows=[]
    for (k,t,name),v in sorted(periods.items()):
        a,b=map(mean,zip(*v));rows.append((k,keys[k],t,name,a,b,(a+b)/2,"本人、替补、固定诗人的逐级同场实绩"))
    for r in read(official_file):
        if r["身份"] not in OFFICIAL:continue
        vals={}
        for module in ("五日","十七岗位","控制题"):
            a,b=(float(r[module+sh+"贡献pp"]) for sh in ("混合","诗人"))
            vals[module]=a,b;rows.append((r["身份"],r["本职"],int(r["Tier"]),module,a,b,(a+b)/2,"正式官方三席实测"))
        if any(abs(sum(v[i] for v in vals.values())-float(r["九成"+sh+"净增pp"]))>1e-8 for i,sh in enumerate(("混合","诗人"))):
            raise ValueError(("official subtotal",r["身份"],r["Tier"]))
    if len(rows)!=9*4*3:raise ValueError(("incomplete named class comparison",len(rows)))
    write(folder/"parity-comparison-functional-terms.csv",HEAD,rows)
    return len(rows)


def compare_personal(source_dir,output,datasets):
    from published_rank_report import md,table
    from library import NAMES
    participants={n:base_subject(n).key for n in (*EXPANDED,*OFFICIAL)}
    scores={(r["身份"],int(r["Tier"])):r for r in read(output/"scores.csv") if r["书目条件"]=="同书与必要依赖"}
    calculate(source_dir,output/"official-functional.csv")
    funcs={(r["身份"],int(r["Tier"]),r["模块"]):(float(r["混合队贡献pp"]),float(r["诗人队贡献pp"]))
           for r in read(source_dir/"parity-comparison-functional-terms.csv")}
    official,ext=datasets
    totals=defaultdict(list)
    for lv in range(1,21):
        refs={("Bard",l):tuple(float(v)/100 for v in official["Bard",lv,CN[l]]) for l in LANES}
        for cls,k in participants.items():
            book=ext if cls in EXPANDED else official
            lanes={(k,l):tuple(float(v)/100 for v in book[k,lv,CN[l]]) for l in LANES}
            totals[k,tier(lv)].append(common_damage(k,lv,tier(lv),refs|lanes))
    core={}
    for (k,t),points in totals.items():
        physical=tuple(map(mean,zip(*points)))
        modules=(funcs[k,t,"五日"],physical,funcs[k,t,"十七岗位"],funcs[k,t,"控制题"])
        seats=tuple(map(sum,zip(*modules)))
        current=scores[k,t]
        if current["主版本"]!="标准" or any(abs(seats[i]-float(current[n+"队净增pp"]))>1e-7 for i,n in enumerate(("混合","诗人"))):
            raise ValueError(("four independently measured modules do not explain the two actual scores",k,t))
        core[k,t]=tuple(map(mean,modules))
    comparisons=[]
    for x,ys in (("Blood Hunter",("Fighter","Ranger")),("Illrigger",("Fighter","Ranger")),
                 ("Pugilist",("Monk",)),("Psion",("Wizard","Sorcerer"))):
        for y in ys:
            a,b=participants[x],participants[y]
            difference=float(scores[a,4]["综合定档分"])-float(scores[b,4]["综合定档分"])
            comparisons.append((NAMES[x]+" − "+NAMES[y],f"{difference:+.3f}",
                                *(f"{u-v:+.3f}" for u,v in zip(core[a,4],core[b,4],strict=True))))
    lines=["# 四个扩展本职的同条件对照","",
           "每个括号内是当阶的综合定档分。下方分项差使用两支队伍平均的席位净增百分点，各列已乘相应权重。综合分还要应用当阶量尺和资格上限。[全体阶段表](ranks.md) · [两队实值](scores.csv)","",
           *table(["本职","T1","T2","T3","T4"],[(NAMES[n]+" · "+n,*(scores[k,t]["综合档"]+"（"+scores[k,t]["综合定档分"]+"）" for t in range(1,5))) for n,k in participants.items()]),"",
           "## T4 分差","",*table(["配对","综合分差","五日 50%","个人伤害 10%","独立岗位 22%","受控题 18%"],comparisons)]
    md("class-comparisons.md",lines,output)
    return len(core)*2


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--folder",type=Path,default=WORK/"results")
    p.add_argument("--official",type=Path,default=WORK/"verification/official-full/official-functional.csv")
    a=p.parse_args();print(calculate(a.folder.resolve(),a.official.resolve()),"independent functional terms")
