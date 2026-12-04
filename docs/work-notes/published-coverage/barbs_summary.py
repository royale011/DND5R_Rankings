"""Summarize the within-roll intervention separately from shared rules and whole-feat purchases."""
from collections import defaultdict
from statistics import mean
import argparse
import json
import time
from barbs_results import WORK,FIXED,study_plan,absolute
from library import HERE,read,write,write_bytes
from official_func_summary import FIELDS
from model_scores import samplepair


def replicate(key,lv,days,fields,j):
    t=1+(lv>=5)+(lv>=11)+(lv>=17)
    day=[10*sum(days[j][key,k,s]["gain"] for k in range(5*(t-1),5*t)) for s in (0,1)]
    field=[0.,0.]
    for i,(_,mass) in enumerate(FIELDS):
        for c in (0,1):
            v=samplepair(fields[key,i,c,0],fields["Ref",i,c,0],fields[FIXED,i,c,0],j)
            for s in (0,1):field[s]+=v[s]*mass/2
    return day,field


def repeat(study,tag):
    plan=study_plan(study)
    tiers=defaultdict(list)
    jobs=list(plan["jobs"])
    if study=="published-confirmation":jobs.extend([["final-selective","standard",lv,512] for lv in range(1,21)])
    for group,region,lv,n in jobs:
        source_study="selective-confirmation" if group=="final-selective" else study
        t=1+(lv>=5)+(lv>=11)+(lv>=17)
        results={}
        for m in ("on","off"):
            days,fields=absolute(group,region,lv,m,source_study)
            for key in {k for k,_,_,_ in fields if k not in ("Ref",FIXED) and not k.endswith("@paid-drops")}:
                for j in (0,1):results[key,j,m]=replicate(key,lv,days,fields,j)
        for key,j,m in results:
            if m!="on":continue
            for s in (0,1):
                for i,name in enumerate(("五日","17岗位")):
                    tiers[group,region,key,t,s,j,name].append(results[key,j,"on"][i][s]-results[key,j,"off"][i][s])
    output=defaultdict(dict)
    for (g,r,k,t,s,j,n),v in tiers.items():output[g,r,k,t,s,n][j]=mean(v)
    write(f"barbs-{tag}-replicate-deltas.csv.gz",["输入组","环境","身份","Tier","队伍","模块","确认甲开减关pp","确认乙开减关pp","两批均值pp","同方向"],
          [(*k,v[0],v[1],mean(v.values()),v[0]*v[1]>=0) for k,v in sorted(output.items())])


def report():
    data=defaultdict(dict)
    for r in read(HERE/"barbs-official-tiers.csv"):
        if r["环境"]=="standard":
            data[r["身份"],int(r["Tier"])][r["模块"],int(r["队伍"])]=r
    def take(k,t,column):
        # The two teams carry equal weight. Day and field contributions already include 50% / 22%.
        return sum(mean(float(data[k,t][mod,s][column]) for s in (0,1)) for mod in ("五日","十七岗位"))
    def cent(k,t,col):return f"{take(k,t,col):+.3f}"
    changes=[(take(k,t,"启用减关闭pp"),k,t) for k,t in data]
    positive=max(changes);negative=min(changes)
    lines=["# 银光锐语的实测影响","",
      "下表给出同一联合引擎、两次独立确认下的整评席位净增百分点。每项已经计入五日的 50% 和现场岗位的 22%，两支队伍各占一半。开启减关闭是这道法术连同其实际占用准备位的边际贡献。修正旧评时另用开启减旧施法规则的差。其他共同规则变动和重新预选战术保留在各自列中。",
      "","| 本职 | T1 开减关 pp | T2 | T3 | T4 |","|---|---:|---:|---:|---:|"]
    for k,cn in (("Bard","吟游诗人"),("Sorcerer","术士"),("Wizard","法师"),("Cleric","牧师"),("Fighter","战士"),("Warlock","魔契师")):
        lines.append("| "+cn+" | "+" | ".join(cent(k,t,"启用减关闭pp") for t in range(1,5))+" |")
    lines+=["",f"151 个身份、604 个阶段中，上述两模块的最大正向差为 {positive[1]} T{positive[2]}（{positive[0]:+.3f} pp），最低为 {negative[1]} T{negative[2]}（{negative[0]:+.3f} pp）。未携带者仍可能因同组诗人交出反应或原有法术而发生席位净增变化。两批单独结果可查看边界案例的方向是否一致。[官方逐阶双席](barbs-official-tiers.csv) · [两批确认](barbs-official-replicate-deltas.csv.gz) · [五日各岗与普通替补](barbs-official-days.csv.gz) · [17 岗位锁定与开放动作](barbs-official-fields.csv.gz)",
      "","扣除原本准备的法术是一部分真实代价。出版法术与斯翠海文 UA 同名特性、无槽使用和学派宗师常式分别核算。守闸内生的光耀伤害没有敌方成功掷骰，箭阵则另有射手确实在 60 尺视野内的条件试验。[来源与基础规则](barbs-rules.md) · [条件守闸与其余控制题](barbs-residual-controls.csv.gz) · [原始触发和优势](barbs-official-uses.csv.gz)"]
    if (HERE/"barbs-purchases.csv").is_file():lines+=["","另付普通选法、占用奥法结社的明文自选、替换实际塑能专长、改投同一学派恩惠的常式、交出蛛网魔杖等条件不占中心人物的额外份额。每个对照保留真正换掉的资源。[付费条件实值](barbs-purchases.csv) · [各窗口可替换的真实构筑份额](barbs-purchase-eligibility.csv.gz)"]
    if (HERE/"barbs-published-run.json").is_file():lines+=["","扩展身份使用其对应出版上限、书架和设定。满编第四席统一沿用官方已付法术选择，独立岗位也对齐相同诗人。角色、世界和种子一致的原确认按条件复用，重新选策略和具名能力同时生效的结果以联合实测为准。两种对照重演同一组角色、世界、骰流和锁定的开术策略。[出版资源逐阶双席](barbs-published-tiers.csv) · [同源重放凭证](barbs-published-run.json)"]
    if (HERE/"barbs-purchases-strict.csv").is_file():lines+=["","正式个人回合与存活目标的另付资源对照也已确认。[新窗口下的专长与物品](barbs-purchases-strict.csv)"]
    if (HERE/"barbs-fixed-rear-effects.csv.gz").is_file():lines+=["","可以分别核对统一后援和真正继承本职的早期角色。生效前的真实构筑、同场参照和各确认的实值都保留。[固定后援影响](barbs-fixed-rear-effects.csv.gz) · [早期继承](barbs-early-inheritance-summary.csv)"]
    write_bytes(HERE/"barbs-results.md",("\n".join(lines)+"\n").encode("utf8"))


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--study");p.add_argument("--tag");p.add_argument("--report",action="store_true")
    p.add_argument("--after",action="store_true");a=p.parse_args()
    if a.after:
        while not (WORK/(a.tag+"-published.json")).is_file():time.sleep(45)
    if a.study:repeat(a.study,a.tag)
    if a.report:
        while not (HERE/"barbs-official-tiers.csv").is_file():time.sleep(45)
        report()
