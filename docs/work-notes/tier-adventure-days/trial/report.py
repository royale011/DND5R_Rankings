"""从已对准的新分、旧分与独立复投发布分布、排序和变化原因。"""
from collections import Counter,defaultdict
from decimal import Decimal
from statistics import mean,median
import math
from calculate import HERE,NOTES,PREVIOUS,SHELLS,TIERS,CLASSES,SUBS,SUBJECTS,CARDS,GRADES,INDEX,project,rows
from publish_trial import slug

def save(name,text):
    raw=("\n".join(text).rstrip()+"\n").encode("utf8")
    path=HERE/name
    if not path.exists() or path.read_bytes()!=raw:path.write_bytes(raw)

def link(row):
    k=row["身份"]
    if k in CLASSES:return f"[{row['名称']} {k}](../../base-class-trial/sheets/{k}.md)"
    s=SUBS[k];return f"[{s.cn}（{s.source}）](../../official-subclass-trial/reviews/{slug(s)}.md)"

def label(r):return f"{r['综合档']}（{float(r['综合定档分']):.3f}）"
def ordered(entries):return sorted(entries,key=lambda r:(-Decimal(r["综合定档分"]),r["身份"].casefold()))

def ranks(entries,field="综合定档分"):
    ordered_rows=sorted(entries,key=lambda r:-Decimal(r[field]))
    assign={};prior=None
    for i,r in enumerate(ordered_rows,1):
        if Decimal(r[field])!=prior:
            rank=i;prior=Decimal(r[field])
        assign[r["身份"]]=rank
    return assign

def average_ranks(vals):
    seq=sorted(range(len(vals)),key=vals.__getitem__);out=[0.]*len(vals);i=0
    while i<len(seq):
        j=i+1
        while j<len(seq) and vals[seq[j]]==vals[seq[i]]:j+=1
        for k in seq[i:j]:out[k]=(i+j+1)/2
        i=j
    return out

def correlation(x,y):
    a,b=average_ranks(x),average_ranks(y);ma,mb=mean(a),mean(b)
    divisor=math.sqrt(sum((v-ma)**2 for v in a)*sum((v-mb)**2 for v in b))
    return sum((s-ma)*(t-mb) for s,t in zip(a,b))/divisor if divisor else 0

def publish():
    records=list(rows(HERE/"scores.csv"));by={(r["身份"],int(r["Tier"])):r for r in records}
    officials=[r for r in records if r["范围"]=="官方子职"]
    assert len(records)==604 and len(officials)==540
    groups={t:ordered([r for r in officials if int(r["Tier"])==t]) for t in TIERS}
    lines=["# 分阶段冒险日重测 · 综合评级总表","",
           "2026 年 12 月 1 日。每个括号内是可直接查档的综合定档分。十三个无子职职业按英文名排列，随后按 T1 至 T4 分别列出 135 个第一方子职。EGW 三项单列。两支队伍各半，每个等级各跑本阶五种冒险日。0–70 分，每档 5 分。","",
           "[两半都经复核的最终总表](../field-trial/index.md) · [本版口径](protocol.md) · [分布与改档原因](findings.md) · [所有新旧分和分项净增](scores.csv) · [两队逐级实测](day-levels.csv.gz) · [上轮三日版](../../overall-score-trial/index.md)","",
           "## 第一部分 · 无子职基础职业","","| 基础职业 | T1 | T2 | T3 | T4 |","|---|---:|---:|---:|---:|"]
    for k in sorted(CLASSES):
        lines.append("| "+link(by[k,1])+" | "+" | ".join(label(by[k,t]) for t in TIERS)+" |")
    lines+=["","## 第二部分 · 官方子职按各阶定档分降序","","同分并列，行序用英文身份消除排版歧义。上一轮列沿用上一轮的分与档。五日净增只看占 50% 的新冒险日，扩展净增还含另一半既有岗位，两者的单位都是百分点。","",
            "[T1](#t1) · [T2](#t2) · [T3](#t3) · [T4](#t4) · [EGW](#egw)"]
    for t,group in groups.items():
        pos=ranks(group);old=ranks(group,"上轮分")
        lines+=["",f"### T{t}","",f"{len(group)} 项，最低 {float(group[-1]['综合定档分']):.3f}，中位 {median(float(r['综合定档分']) for r in group):.3f}，最高 {float(group[0]['综合定档分']):.3f}。","",
                "| 名次 | 职业 | 子职（出版物） | 综合档（定档分） | 上轮档（分） | 上轮名次 | 五日净增 | 扩展净增 |",
                "|---:|---|---|---:|---:|---:|---:|---:|"]
        for r in group:
            k=r["身份"]
            lines.append(f"| {pos[k]} | {r['职业']} | {link(r)} | **{label(r)}** | {r['上轮档']}（{float(r['上轮分']):.3f}） | {old[k]} | {float(r['新五日净增pp']):+.2f} | {float(r['新扩展净增pp']):+.2f} |")
    lines+=["","### EGW","","| 职业 | 子职 | T1 | T2 | T3 | T4 |","|---|---|---:|---:|---:|---:|"]
    for r in sorted((r for r in records if r["范围"]=="EGW对照" and r["Tier"]=="1"),key=lambda x:x["身份"]):
        lines.append("| "+r["职业"]+" | "+link(r)+" | "+" | ".join(label(by[r["身份"],t]) for t in TIERS)+" |")
    save("index.md",lines)

    deck=list(rows(HERE/"day-levels.csv.gz"))
    cases=defaultdict(dict)
    for r in deck:
        if r["用途"]!="中心":continue
        cases[r["身份"],int(r["Tier"]),r["任务"],r["队伍"]][int(r["等级"])]=r
    diag=["# 换成二十种冒险日以后","","[完整排序](index.md) · [模型与复算](protocol.md) · [所有条件原值](scores.csv)","",
          "## 分布与来源","","| 综合档 | T1 | T2 | T3 | T4 |","|---|---:|---:|---:|---:|"]
    for g in reversed(GRADES):
        diag.append("| "+g+" | "+" | ".join(str(sum(r["综合档"]==g for r in groups[t])) for t in TIERS)+" |")
    diag+=["","| 阶段 | 上／同／下 | 只换题时跨档 | 换高档资格另跨档 | 重新标定再跨档 | 甲乙两批同档 | 整职留出同档 | 撤一张新卡会跨档 |",
            "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for t,group in groups.items():
        count=lambda pred:sum(pred(r) for r in group)
        up=count(lambda r:int(r["档差"])>0);down=count(lambda r:int(r["档差"])<0)
        diag.append(f"| T{t} | {up}／{135-up-down}／{down} | {count(lambda r:r['只换日程档']!=r['上轮档'])} | {count(lambda r:r['旧尺新资格档']!=r['只换日程档'])} | {count(lambda r:r['综合档']!=r['旧尺新资格档'])} | {count(lambda r:r['甲批档']==r['乙批档'])}/135 | {count(lambda r:r['留职档']==r['综合档'])}/135 | {count(lambda r:int(r['撤单题跨档数'])>0)}/135 |")
    diag+=["","前三列改动依次在同一对象上进行。一个角色可能先上调、后因该阶整体刻度变化再下调。两次独立复投各自重验高档资格，采用同一套公开换算尺。整职留出每次移掉该职业全部第一方子职与四个阶段的标定参照。","",
            "## 用同样的权重幅度检查选题影响","",
            "原三日撤一道会重分总评的 16.67%，新五日撤一道会重分 10%。中列让原三日也只重分总评的 10%。三种情况各自冻结发表时的量尺和资格，仅计一次或以上跨档的现行第一方子职。不同题目数量也意味着每个角色接受三次或五次撤题检验。","",
            "| 阶段 | 旧三日撤一整题 | 旧三日各次只重分 10% | 新五日各次重分 10% |","|---|---:|---:|---:|"]
    historical={(r["身份"],int(r["Tier"])):r for r in rows(PREVIOUS/"scores.csv")}
    old_map={int(r["Tier"]):tuple(float(r[c]) for c in ("原始净增中心pp","档序中心","每pp档序斜率")) for r in rows(PREVIOUS/"conversion.csv")}
    old_changes=defaultdict(set);equal_changes=defaultdict(set)
    for r in rows(HERE.parent/"old-day-leaveout.csv"):
        k,t=r["身份"],int(r["Tier"])
        if (k,t) not in by or by[k,t]["范围"]!="官方子职":continue
        old=historical[k,t]
        if r["原档"]!=r["同尺对照档"]:old_changes[t].add(k)
        q=float(old["扩展净增pp"])+.60*float(r["总评原始净增变化pp"])
        if project(q,old_map[t],old["资格上限"])[2]!=old["新档"]:equal_changes[t].add(k)
    for t,group in groups.items():
        diag.append(f"| T{t} | {len(old_changes[t])} / 135 | {len(equal_changes[t])} / 135 | {sum(int(r['撤单题跨档数'])>0 for r in group)} / 135 |")
    diag+=["","## 独立复投跨线的角色","","下列列出各阶最接近或跨过档线的例子。同一场景正式公布一个定档分，两批的波动与桌风区间可在逐格表内查到。",""]
    for t,group in groups.items():
        unstable=[r for r in group if r["甲批档"]!=r["乙批档"]]
        if not unstable:
            diag.append(f"- T{t} 的 135 项在两批结果中均同档。");continue
        shown=sorted(unstable,key=lambda r:-abs(float(r["甲批分"])-float(r["乙批分"])))[:3]
        marks="、".join(f"{link(r)} {r['甲批档']} {float(r['甲批分']):.3f}／{r['乙批档']} {float(r['乙批分']):.3f}" for r in shown)
        diag.append(f"- T{t} 两批有 {len(unstable)} 项跨线，例为{marks}。")
    diag+=["","## 各阶榜首与最明显的变动",""]
    for t,group in groups.items():
        highest=group[0];tops=[r for r in group if r["综合定档分"]==highest["综合定档分"]]
        diag.extend([f"### T{t}","","榜首为"+"、".join(link(r) for r in tops)+f"，{label(highest)}。其五种日程的相对替补净增分别为 "+
            "、".join(f"{CARDS[(t-1)*5+i]['name']} {float(highest[c+'日pp']):+.2f} pp" for i,c in enumerate("ABCDE"))+"。",""])
        for direction,pool in (("上移",max),("下移",min)):
            r=pool(group,key=lambda r:float(r["综合定档分"])-float(r["上轮分"]))
            ch=float(r["综合定档分"])-float(r["上轮分"])
            strongest=max("ABCDE",key=lambda c:float(r[c+"日pp"]));weakest=min("ABCDE",key=lambda c:float(r[c+"日pp"]))
            desc=lambda c:f"{CARDS[(t-1)*5+ord(c)-65]['name']} {float(r[c+'日pp']):+.2f} pp"
            diag.append(f"- 分数{direction}幅度的一端为{link(r)}。上轮 {r['上轮档']}（{float(r['上轮分']):.3f}），本轮 {label(r)}，变动 {ch:+.3f} 分。五日中贡献最高为{desc(strongest)}，最低为{desc(weakest)}。")
        diag.append("")
    diag+=["## 旗将与战士底盘","","SCAG 紫龙骑士／骑将已退出样本。对 FRHoF 旗将与同级战士，用相同日程与同队替补计算以下差量。","",
           "| 阶段 | 战士 | FRHoF 旗将 | 五日席位净增差 | 差距最大的日程 |","|---|---:|---:|---:|---|"]
    for t in TIERS:
        a=by["Fighter",t];b=by["Fighter/Banneret/FRHoF",t]
        gaps=[float(b[c+"日pp"])-float(a[c+"日pp"]) for c in "ABCDE"];i=max(range(5),key=lambda i:abs(gaps[i]))
        diag.append(f"| T{t} | {label(a)} | {label(b)} | {float(b['新五日净增pp'])-float(a['新五日净增pp']):+.2f} pp | {CARDS[5*(t-1)+i]['name']} {gaps[i]:+.2f} pp |")
    diag+=[""]
    diag.extend(["## 能否迁移到另一张题","","| 外部场景 | 实测等级 | 全部子职 ρ | 13 个底盘 ρ |",
                 "|---|---:|---:|---:|"])
    from calculate import EXTRA_NAMES,HOLD_LEVELS
    for t,group in groups.items():
        bases=[by[k,t] for k in CLASSES]
        def corr(pool):return correlation([float(r["新扩展净增pp"]) for r in pool],[float(r["外部题净增pp"]) for r in pool])
        diag.append(f"| {EXTRA_NAMES[t-1]} | {HOLD_LEVELS[t-1]} | {corr(group):+.3f} | {corr(bases):+.3f} |")
    diag+=["","ρ 是并列取平均名次的 Spearman 相关。每阶只有一张外部题，且在该阶指定的一个等级运行。这项对照反映迁移到这一题时的排序，用于发现题材偏差。","",
           "## 20 级维克那窗口","","列出各底盘在三道半位面、压到门槛、实际用钟琴这三个阶段的原始队伍成果。其他角色和替补分别按自己预选的分工行动。最后一列为两队平均的真实终局胜负净增。","",
           "| 无子职职业 | 混合队拆除均数／到门槛／放逐 | 诗人队拆除均数／到门槛／放逐 | 相对替补 |",
           "|---|---:|---:|---:|"]
    for k in sorted(CLASSES):
        rr=[cases[k,4,CARDS[19]["name"],s][20] for s in SHELLS]
        fmt=lambda r:f"{float(r['已拆半位面均数']):.2f}／{float(r['曾到50HP比例']):.1%}／{float(r['成功放逐比例']):.1%}"
        diag.append(f"| {CLASSES[k]} | {fmt(rr[0])} | {fmt(rr[1])} | {mean(float(r['席位净增pp']) for r in rr):+.2f} pp |")
    diag+=["","逐级两队原值、两次抽样、资格门槛与各项撤题结果都保留在表内。名次接近时可先看该角色在两种队伍、不同题材下的变化，再判断差距能否稳定解释。[完整分数](scores.csv) · [逐级记录](day-levels.csv.gz) · [桌风与撤题](sensitivity.csv.gz) · [资格复测](retested-gates.csv.gz) · [标定档心](anchors.csv)"]
    control_file=HERE/"book-controls.csv"
    if control_file.is_file():
        cs={(r["身份"],r["队伍"],int(r["等级"]),r["条件"]):float(r["整队交付%"]) for r in rows(control_file)}
        diag+=["","## 单独改变一个模组条件","","以下全部采用普通混合队、同一批骰和中心预选分工。冰冠五人配置额外加入一名同等护卫。维克那的两充条件给出已消耗五充的共同神器，视为入场既定库存。没有独立余位时，即使已经摸到第三个秘密也不能完成最后付款。","",
               "| 受评席 | 冰冠四人／五人交付 | 维克那中心／只余两充胜率 | 只有两项／已有十五项秘密的胜率 |","|---|---:|---:|---:|"]
        for k in ("Ref","Fighter","Cleric","Wizard","Bard"):
            val=lambda lv,c:f"{cs[k,SHELLS[0],lv,c]:.2f}%"
            diag.append(f"| {CLASSES.get(k,'普通替补')} | {val(19,'center')}／{val(19,'bookFive')} | {val(20,'center')}／{val(20,'rodTwo')} | {val(20,'secretLow')}／{val(20,'secretHigh')} |")
        diag+=["","在已把钟琴用于放逐卡斯、又赶在下一次黎明前决战的单独对照中，所有队伍均未能按原书路线完成放逐。中央日程允许在印记城休整。[全部具名条件对照](book-controls.csv) · [最终两半都经复核的排序](../field-trial/index.md)"]
    save("findings.md",diag)

if __name__=="__main__":publish()
