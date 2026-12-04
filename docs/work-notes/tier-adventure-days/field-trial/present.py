"""最终四阶总表，并提供两次重建的分数、贡献与跨档原因。"""
import csv
from collections import Counter,defaultdict
from decimal import Decimal
from statistics import mean,median,correlation
from rank import HERE,TRIAL,PREVIOUS,SUBJECTS,CLASSES,SUBS,INDEX,GRADES,TIERS,FIELDS,GROUPS,rows
from publish_trial import slug

def md(name,lines):
    data=("\n".join(lines).strip()+"\n").encode("utf8")
    p=HERE/name
    if not p.exists() or p.read_bytes()!=data:p.write_bytes(data)
def mark(r):return f"{r['综合档']}（{float(r['综合定档分']):.3f}）"
def link(r):
    k=r["身份"]
    if k in CLASSES:return f"[{CLASSES[k]} {k}](../../base-class-trial/sheets/{k}.md)"
    s=SUBS[k];return f"[{s.cn}（{s.source}）](../../official-subclass-trial/reviews/{slug(s)}.md)"
def position(group,col):
    nums=sorted([Decimal(r[col]) for r in group],reverse=True);return {r["身份"]:nums.index(Decimal(r[col]))+1 for r in group}

def main():
    results=list(rows(HERE/"scores.csv"));by={(r["身份"],int(r["Tier"])):r for r in results}
    official={t:sorted((r for r in results if r["范围"]=="官方子职" and int(r["Tier"])==t),
                      key=lambda r:(-Decimal(r["综合定档分"]),r["身份"].casefold())) for t in TIERS}
    lines=["# 最终综合评级 · 四阶冒险日与分阶段岗位","",
           "2026 年 12 月 1 日。13 个基础职业依英文名排列，每阶 135 个第一方子职依最终分降序排列，3 个 EGW 对照另列。每个括号内都是 0–70 刻度上的综合定档分，显示三位小数，每档 5 分。SCAG 旧版已由 FRHoF 旗将取代。","",
           "[分布与判读](findings.md) · [权重决定](design.md) · [计算口径与验证](protocol.md) · [604 格完整分数](scores.csv) · [17 类新岗位的逐人四阶实值](functional-tiers.csv) · [只更换冒险日时的排序](../trial/index.md)","",
           "## 第一部分 · 基础职业","","| 基础职业 | T1 | T2 | T3 | T4 |","|---|---:|---:|---:|---:|"]
    for k in sorted(CLASSES):lines.append("| "+link(by[k,1])+" | "+" | ".join(mark(by[k,t]) for t in TIERS)+" |")
    lines+=["","## 第二部分 · 官方子职","","最终同分并列。相同的公布分用英文身份决定行序。五日版指只更换前 50% 的整日任务，最右列是最终两队等权的原始席位净增，单位为百分点。","",
            "[T1](#t1) · [T2](#t2) · [T3](#t3) · [T4](#t4) · [EGW](#egw)"]
    for t,group in official.items():
        ranks=position(group,"综合定档分");prev=position(group,"五日版分");d=Counter(r["综合档"] for r in group)
        v=[float(r["综合定档分"]) for r in group]
        lines+=["",f"### T{t}","",f"范围 {min(v):.3f}–{max(v):.3f}，中位数 {median(v):.3f}。分布为"+"、".join(f"{g} {d[g]}" for g in reversed(GRADES) if d[g])+"。","",
                "| 名次 | 职业 | 子职（出版物） | 最终档（定档分） | 只换冒险日的档（分） | 当时名次 | 最终席位净增 |",
                "|---:|---|---|---:|---:|---:|---:|"]
        for r in group:
            k=r["身份"];lines.append(f"| {ranks[k]} | {r['职业']} | {link(r)} | **{mark(r)}** | {r['五日版档']}（{float(r['五日版分']):.3f}） | {prev[k]} | {float(r['最终扩展净增pp']):+.3f} |")
    lines+=["","### EGW","","| 职业 | 子职 | T1 | T2 | T3 | T4 |","|---|---|---:|---:|---:|---:|"]
    for k in sorted(k for k in SUBJECTS if k not in CLASSES and SUBS[k].source=="EGW"):
        lines.append("| "+CLASSES[SUBJECTS[k]]+" | "+link(by[k,1])+" | "+" | ".join(mark(by[k,t]) for t in TIERS)+" |")
    md("index.md",lines)
    findings=["# 两次换题后，哪些结论成立","",
              "先用按阶段设计的二十张完整任务替换旧三日并保存成绩，再重测剩余部分。最终 50% 来自两套队伍中的整日交付，23% 来自原有独立测量，27% 来自分阶段岗位，其中 5% 是对同一组正式伤害实值按出版遭遇窗口重新取样。两次变动可以逐格分开检查。[当前总表](index.md) · [五日版](../trial/index.md) · [三日版](../../overall-score-trial/index.md)","",
              "## 档位分布","","| 档位 | T1 | T2 | T3 | T4 |","|---|---:|---:|---:|---:|"]
    for g in reversed(GRADES):findings.append("| "+g+" | "+" | ".join(str(sum(r["综合档"]==g for r in official[t])) for t in TIERS)+" |")
    findings+=["","| 阶段 | 相对只换日程的版本，上／同／下 | 原尺度只换单项时跨档 | 换高档资格再跨档 | 重标后再跨档 | 两批独立结果同档 | 整职留出同档 | 去掉五日中的某一题会跨档 |",
               "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for t,group in official.items():
        cnt=lambda fn:sum(fn(r) for r in group)
        up=cnt(lambda r:int(r["相对五日版档差"])>0);down=cnt(lambda r:int(r["相对五日版档差"])<0)
        findings.append(f"| T{t} | {up}／{135-up-down}／{down} | {cnt(lambda r:r['五日版档']!=r['只换单项档'])} | {cnt(lambda r:r['沿旧尺新资格档']!=r['只换单项档'])} | {cnt(lambda r:r['综合档']!=r['沿旧尺新资格档'])} | {cnt(lambda r:r['甲批档']==r['乙批档'])}/135 | {cnt(lambda r:r['留职档']==r['综合档'])}/135 | {cnt(lambda r:int(r['撤日跨档数'])>0)}/135 |")
    findings+=["","资格仅决定一个角色是否有机会越过 S／S+ 的上限，进入相应档位仍须有足够的净增分。个体的分数可能上升，位次也可能随其他职业的进步下降。上述跨档列依实际操作次序计算，不能直接相加。","",
               "## 哪些单项改变了综合判断","",
               "以下每项用百分点说明它对原始席位净增的影响。局部贡献为负，代表从标准场换到该阶段的另一种工作后，超过替补的幅度缩小。",""]
    last={r["身份"]:r for r in official[4]}
    requested=[official[1][0],official[2][0],by["Artificer/Artillerist/EFA",4],official[4][0],by["Fighter/Banneret/FRHoF",4]]
    seen=set()
    for r in requested:
        key=r["身份"],r["Tier"]
        if key in seen:continue
        seen.add(key);deltas=[(g,float(r[g+"差pp"])) for g in GROUPS]
        dominant=sorted(deltas,key=lambda x:-abs(x[1]))[:3];t=r["Tier"]
        findings.append(f"- T{t} {link(r)}由 {r['五日版档']}（{float(r['五日版分']):.3f}）到 **{mark(r)}**。原始净增由 {float(r['五日版扩展净增pp']):.2f} 到 {float(r['最终扩展净增pp']):.2f} pp。绝对影响最大的三项为"+"、".join(f"{g} {d:+.2f} pp" for g,d in dominant)+"。")
    skills=[r for r in rows(HERE/"functional-tiers.csv") if r["身份"]=="Artificer/Artillerist/EFA" and r["Tier"]=="4" and r["岗位"] in [n for n,_ in FIELDS[:3]]]
    findings+=["","T4 魔炮师的三个新保护岗位可以分别核对。受评席和替补使用相同外部配发，魔炮师可直接救人，危急时可以放弃架炮。移交的伤员获救后有自己的移动。","",
               "| 保护岗位 | 魔炮师本席完成率 | 普通替补完成率 | 两队等权后对总评贡献 |","|---|---:|---:|---:|"]
    for r in skills:findings.append(f"| {r['岗位']} | {float(r['本席完成%']):.2f}% | {float(r['普通替补完成%']):.2f}% | {float(r['加权后计入总评pp']):+.3f} pp |")
    findings+=["","[全部职业的逐模块差额](contributions.csv.gz) · [分阶段岗位的完成率与同队归因](functional-tiers.csv)","",
               "## 这套排序对题材和骰流有多敏感","",
               "| 阶段 | 外部对照 | 仅换整日时的秩相关 | 两半都修订后的秩相关 | 有公布档线复投差异的样本 |","|---|---|---:|---:|---:|"]
    outside=["四级银龙考验","九级琥珀神庙","十二级远域遗留问题","二十级九狱契约"]
    for t,group in official.items():
        y=[float(r["外部题净增pp"]) for r in group]
        before=correlation([float(r["五日版扩展净增pp"]) for r in group],y,method="ranked")
        after=correlation([float(r["最终扩展净增pp"]) for r in group],y,method="ranked")
        findings.append(f"| T{t} | {outside[t-1]} | {before:+.3f} | {after:+.3f} | {sum(r['甲批档']!=r['乙批档'] for r in group)} / 135 |")
    findings+=["","每阶外部对照只有一个等级的一题。它检验这个场合的迁移能力，题材不同，排序可以不同。去掉任一张整日任务、改用另一种岗位环境或按另一本冒险取伤害机会的结果，均在敏感性表保存。","",
               "| 阶段 | 撤题后个人最大分差的中位数 | 有一次跨两档或更多的人数 | 单独撤掉哪张卡跨档者最多 |","|---|---:|---:|---|"]
    omit=defaultdict(list);tallies=defaultdict(Counter)
    for item in rows(HERE/"sensitivity.csv.gz"):
        if not item["条件"].startswith("去掉 "):continue
        k,t=item["身份"],int(item["Tier"]);center=by[k,t]
        if center["范围"]!="官方子职":continue
        delta=abs(INDEX[item["档位"]]-INDEX[center["综合档"]])
        omit[k,t].append((delta,abs(float(item["定档分"])-float(center["综合定档分"]))))
        if delta:tallies[t][item["条件"][3:]]+=1
    for t,group in official.items():
        ds=[omit[r["身份"],t] for r in group]
        scene,count=tallies[t].most_common(1)[0]
        findings.append(f"| T{t} | {median(max(n for _,n in rr) for rr in ds):.2f} | {sum(max(g for g,_ in rr)>=2 for rr in ds)} / 135 | {scene}（{count} 项） |")
    findings.append("")
    for t,group in official.items():
        unstable=[r for r in group if r["甲批档"]!=r["乙批档"]]
        if unstable:
            examples=sorted(unstable,key=lambda r:-abs(float(r["甲批分"])-float(r["乙批分"])))[:4]
            findings.append(f"- T{t} 两批跨档的例子包括"+"、".join(f"{link(r)} {r['甲批档']} {float(r['甲批分']):.3f}／{r['乙批档']} {float(r['乙批分']):.3f}" for r in examples)+"。")
    findings+=["","## 作为单项检验的读法","",
               "在有已知肉食／财物的风车现场，任何能把交易完成的人都能解除威胁。给出口令的鲜血厅现场也可能完全由普通人交付。这些格的绝对达成能很高，独有贡献仍接近零。指定的独有香炉已经毁坏时，任意一般制造或修理也不会凭空还原封魂权限。把这三种对照与同一职业的专长、准备和行动时限放在一起，能定位哪一项私设确实增加了别人没有的权限。[逐级照录的数据](functional-fields.csv.gz)","",
               "正式六项 DPR 的原始削血百分比与档线继续可查。新增的伤害机会只改变它们进入综合分时的份额。一张图里有一大群敌人并不等于给远程 AOE 多算六次样本，给出确定交换价码也不会让交涉能力自动升档。","",
               "[完整分数、历次对照及资格](scores.csv) · [控除条件与留出试验](sensitivity.csv.gz) · [高档量化证据](field-gates.csv.gz) · [伤害窗口](damage-opportunities.csv) · [初始功能与六项 DPR](../../official-subclass-trial/index.md)"]
    md("findings.md",findings)
if __name__=="__main__":main()
