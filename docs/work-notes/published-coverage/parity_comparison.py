"""Write scored head-to-head differences from the actual release, in the scale's original units."""
import argparse
from collections import Counter,defaultdict
from statistics import mean
from pathlib import Path

from library import CORE,HERE,TMP,read,write
from published_rank_report import table,md
from dpr.resource_matrix.model import CN


def scores(root):
    return {(r["身份"],int(r["Tier"])):r for r in read(root/"scores.csv") if r["书目条件"]=="同书与必要依赖"}


def components(root):
    central=scores(root);five={};damage={};roles=defaultdict(float)
    for r in read(root/"components.csv.gz"):
        key=(r["身份"],int(r["Tier"]))
        if key not in central or central[key]["主版本"]!=r["环境"]:continue
        if r["模块"]=="五日":five[key]=float(r["中央贡献pp"])
        if r["模块"]=="伤害":damage[key]=float(r["中央贡献pp"])
    for r in read(root/"field-tiers.csv.gz"):
        key=(r["身份"],int(r["Tier"]))
        if key in central and central[key]["主版本"]==r["环境"]:roles[key]+=float(r["两队加权贡献pp"])
    out={}
    for r in read(root/"official-functional.csv"):
        key=(r["身份"],int(r["Tier"]))
        if key not in central or central[key]["主版本"]!="标准":continue
        groups=[mean(float(r[p+s+"贡献pp"]) for s in ("混合","诗人")) for p in ("五日","十七岗位","控制题")]
        net=float(central[key]["最终扩展净增pp"])
        out[key]=(groups[0],net-sum(groups),groups[1],groups[2])
    for key,r in central.items():
        if key in out:continue
        qty=float(r["最终扩展净增pp"]);v=(five[key],damage[key],roles[key])
        out[key]=(*v,qty-sum(v))
    return out


def compare(previous,latest):
    old,new=scores(previous),scores(latest)
    if set(old)!=set(new):raise ValueError(("unexpected new comparison population",set(old)^set(new)))
    members={r["身份"]:r for r in read(HERE/"identities.csv")}
    sign=Counter();changes=[]
    for key in sorted(old):
        k,t=key;o,n=old[key],new[key];delta=float(n["综合定档分"])-float(o["综合定档分"])
        group=("扩展本职" if k.startswith("base:") else "扩展本职的子职" if n["本职"] not in CORE
               else "官方与荒洲" if members[k]["范围"] in ("官方","EGW对照") else "其他出版子职")
        moved=o["综合档"]!=n["综合档"]
        result=("升档" if delta>0 else "降档") if moved else "同档"
        sign[group,result]+=1
        changes.append((k,n["本职"],t,group,o["综合档"],o["综合定档分"],n["综合档"],n["综合定档分"],
                        f"{delta:+.3f}",o["主版本"],n["主版本"],result))
    write(latest/"parity-score-changes.csv",["身份","本职","Tier","范围","上轮档","上轮分","本轮档","本轮分","显示分差","原主版本","本轮主版本","变动"],changes)
    classes=("Blood Hunter","Illrigger","Pugilist","Psion","Fighter","Ranger","Monk","Wizard","Sorcerer")
    bases={r["本职"]:r["身份"] for r in members.values() if r["名称"]==r["本职"]}
    labels={k:members[v]["中文"] or k for k,v in bases.items()}
    def label(k,t):return new[k,t]["综合档"]+"（"+new[k,t]["综合定档分"]+"）"
    comp=components(latest);pairs=[(x,y) for x,targets in ((classes[0],("Fighter","Ranger")),(classes[1],("Fighter","Ranger")),
          (classes[2],("Monk",)),(classes[3],("Wizard","Sorcerer"))) for y in targets]
    terms=latest/"parity-comparison-functional-terms.csv"
    if terms.is_file():
        positions={"五日":0,"十七岗位":2,"控制题":3}
        for r in read(terms):
            key=r["身份"],int(r["Tier"])
            if abs(comp[key][positions[r["模块"]]]-float(r["两队平均贡献pp"]))>1e-7:
                raise ValueError(("comparison does not match independent functional values",key,r["模块"]))
    sample=[]
    role_values=defaultdict(dict)
    for r in read(latest/"field-tiers.csv.gz"):
        k=r["身份"]
        if int(r["Tier"])==4 and (k,4) in new and r["环境"]==new[k,4]["主版本"]:
            role_values[k][r["岗位"]]=(float(r["本人完成%"]),float(r["两队加权贡献pp"]))
    role_examples=[]
    for x,y in pairs:
        a,b=bases[x],bases[y]
        d=float(new[a,4]["综合定档分"])-float(new[b,4]["综合定档分"])
        prior=float(old[a,4]["综合定档分"])-float(old[b,4]["综合定档分"])
        sample.append((labels[x]+" − "+labels[y],f"{prior:+.3f}",f"{d:+.3f}",
                       *(f"{p-q:+.3f}" for p,q in zip(comp[a,4],comp[b,4],strict=True))))
        left,right=role_values[a],role_values[b]
        if len(left)!=17 or left.keys()!=right.keys():raise ValueError(("missing matched evidence for class comparison",x,y))
        ordered=sorted(left,key=lambda n:(left[n][1]-right[n][1],n))
        def describe(n):
            return f"{n}，{left[n][0]:.1f}% / {right[n][0]:.1f}%（{left[n][1]-right[n][1]:+.3f} pp）"
        role_examples.append((labels[x]+" / "+labels[y],describe(ordered[-1]),describe(ordered[0])))
    damage={}
    named_keys={bases[x] for x in classes}
    for r in read(latest/"damage-tiers.csv.gz"):
        if int(r["Tier"])==4 and r["身份"] in named_keys:
            damage[r["身份"],r["伤害分项"]]=r
    def display(k,lane):
        r=damage[bases[k],lane];return f"{float(r['日常N可归因%']):.2f}% / {float(r['自身追加own可归因%']):.2f}%"
    lines=["# 同条件复测后的综合分差","",
           "表中分差使用相同的 T1–T4 档线和 0–70 综合分。逐身份文件保留了旧分、新分和整条生涯采用的环境。[全量差分](parity-score-changes.csv) · [综合总表](ranks.md) · [复测前的同场对照](class-comparisons.md)","",
           *table(["范围","升档","降档","同档"],[(g,*(sign[g,s] for s in ("升档","降档","同档"))) for g in ("扩展本职","扩展本职的子职","官方与荒洲","其他出版子职")]),"",
           "## 九个参照本职","",
           *table(["本职","T1","T2","T3","T4"],[(labels[x],*(label(bases[x],t) for t in range(1,5))) for x in classes]),"",
           "## T4 的四项贡献","",
           "前两列是 0–70 分的差，后四列是两队平均席位净增的百分点，已经乘入各自权重。正数表示前者领先。高分段资格上限会压缩显示分差。[逐岗位读数](field-tiers.csv.gz) · [两队分项账](components.csv.gz) · [九个本职的功能贡献复算](parity-comparison-functional-terms.csv)","",
           *table(["配对","上轮分差","本轮分差","五日 50%","伤害 10%","岗位 22%","受控 18%"],sample),"",
           "## 同场岗位与个人伤害","",
           "按两队已乘权重的岗位贡献差选出两端。每格先列两名职业本人的完成率，括号内是这一个岗位对分差贡献的百分点。受评者只替换同一个位置。[十七项岗位原表](field-tiers.csv.gz)","",
           *table(["T4 配对","前者相对表现最高的岗位","前者相对表现最低的岗位"],role_examples),"",
           "同一伤害栏依次列日常资源 N、自身追加资源 own 的平均有效削血比例。两列可用来辨别哪一项本职输出造成差距。总表另按实际任务机会和替代席位对这两种能力计分。[各阶六项伤害](damage-tiers.csv.gz)","",
           *table(["T4 本职",CN["close_sustained"],CN["ranged_sustained"],CN["close_burst"],CN["ranged_aoe"]],[
               (labels[x]+" · "+x,*(display(x,CN[n]) for n in ("close_sustained","ranged_sustained","close_burst","ranged_aoe")))
               for x in classes]),"",
           "## 四个扩展本职怎样入场","",
           "- 血猎手按 BH2022 选择战斗风格。射术作用于合格的远程武器，血祭先扣自己的生命值，换手或换武器还要查先前强化的对象。邪狱使用修订版的封印、实际装备和当日剩余用途。单次长休能力能进入关键战斗，但无法保证同一天连续两场都能用。[血猎手的结算](parity_blood.mjs) · [邪狱使的结算](parity_illrigger.mjs)",
           "- 拳斗士用 2024 版。护具和拳套按穿戴者核算，兽用项圈只改善合资格的随从。重击、追加出手、挨打后的资源恢复以及反应防御共同占用这张角色卡。[装备复核](parity_equipment.py) · [拳斗士的结算](parity_pugilist.mjs)",
           "- 灵能使用 2025 年 10 月的 UA Psion。按实际固定的训法、能量骰和高阶选术入场。侦察时，一分钟的预见术准备和三份相隔 65 分钟的文件会给同一固有能力带来不同的兑现率。[能力与技能组合](parity_joint_skills.py) · [出版方的版本说明](https://www.dndbeyond.com/posts/2072-designer-insights-from-unearthed-arcana-psion)","",
           "全部比较使用当级的装备预算、部署时间和任务卡。表中采用的队友均实际支付自己的准备位、法术位与反应。已有队友承担的风险、恢复、技能和攻击分别归到对应席位。[同条件复测范围](extension-audit.md) · [十三个高档资格对手](parity-peer-method.md) · [银光锐语的逐项付款](barbs-rules.md)"]
    md("parity-impact.md",lines,latest)
    print(len(changes),"stage comparisons;",dict(sign),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--before",type=Path,default=TMP/"parity/previous")
    p.add_argument("--after",type=Path,default=TMP/"parity/results")
    a=p.parse_args();compare(a.before.resolve(),a.after.resolve())
