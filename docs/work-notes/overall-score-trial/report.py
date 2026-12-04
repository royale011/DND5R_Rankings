"""从已保存的定档分发布两部分的报告与本轮复核说明。"""
from collections import Counter,defaultdict
from decimal import Decimal
from fractions import Fraction
import hashlib
from statistics import mean,median
from shared import *
from calibrate import GRADES,STEP
from publish_trial import slug


def md(path,lines):
    body=("\n".join(lines).strip()+"\n").encode("utf-8")
    if not path.exists() or path.read_bytes()!=body:path.write_bytes(body)


def sources():
    paths=[BASE/x for x in ("probes.csv.gz","day-decisions.csv.gz","seat-days.csv","overall-candidates.csv","career-cards.csv")]
    paths += [SUB/x for x in ("level-changes.csv.gz","daily-levels.csv.gz","seat-scenarios.csv.gz","career-inputs.csv.gz","overall.csv","revision-index.csv")]
    paths += [NOTES/"dpr-class-matrix/official/profiles.csv.gz",ROOT/".codex/skills/official-dnd-ranking-review/references/ranking-scale.json",ROOT/"5etools-src/data/objects.json"]
    paths += [HERE/x for x in ("shared.py","interventions.py","alarm.py","civil_trials.py","joint_trials.py","field_trials.py",
                              "ward_rolls.mjs","missions.py","calibrate.py","ablation.py",
                              "ward-levels.csv.gz","ward-repeat.csv.gz","alarm-levels.csv.gz","civil-levels.csv.gz","joint-levels.csv.gz",
                              "cleric-guard-ablation.csv","protector-correction.csv","psi-correction.csv")]
    out=[]
    for path in paths:
        with path.open("rb") as f:digest=hashlib.file_digest(f,"sha256").hexdigest()
        out.append([path.relative_to(ROOT).as_posix(),path.stat().st_size,digest])
    write("sources.csv",["仓库文件","字节","SHA256"],out)


def mark(r):
    return f"{r['新档']}（{float(r['综合定档分']):.3f}）"


def panels():
    values=defaultdict(lambda:defaultdict(list))
    for r in rows(HERE/"ward-levels.csv.gz"):
        if r["身份"]=="Ref" or r["保留主动作和专注"]!="0":continue
        d=values[r["身份"],int(r["Tier"])]
        for label,col in (("纯护持全程四人","护持全程四人"),("纯护持终场四人","护持终场四人"),("联合日程解封","后续解封达成")):
            d[label].append(float(r[col]))
    alarm=defaultdict(float)
    for r in rows(HERE/"alarm-levels.csv.gz"):
        if r["身份"]=="Ref" or r["保留主动作和专注"] not in ("0","2"):continue
        key=r["身份"],int(r["等级"]),r["站位"],r["任务"]
        alarm[key]+=(.75 if r["保留主动作和专注"]=="0" else .25)*float(r["指定目标全部达成"])
    for (key,lv,geo,task),p in alarm.items():values[key,tier(lv)][task].append(p)
    for r in rows(HERE/"civil-levels.csv.gz"):
        if r["身份"]=="Ref":continue
        task="双重验签" if "验签" in r["任务条件"] else "连续签收"
        values[r["身份"],int(r["Tier"])][task].append(float(r["整件达成"]))
    labels=("纯护持全程四人","纯护持终场四人","联合日程解封","先攻","豁免","指定一人豁免","双重验签","连续签收")
    write("case-panels.csv",["身份","Tier",*labels],[[k,t,*(100*mean(d[f]) for f in labels)] for (k,t),d in values.items()])


def overall():
    data={(r["身份"],int(r["Tier"])):r for r in rows(HERE/"scores.csv")}
    official=[k for k in SUBJECTS if scope(k)=="官方子职"]
    lines=["# 综合定档分试算 · 职业与子职四阶总表","",
           "**每格为试算档位（综合定档分）。** 定档分采用 0–70 的项目刻度，每档 5 分。A− 从 35 分起，A 从 40 分起，A+ 从 45 分起，S−、S、S+、S++ 分别从 50、55、60、65 分起。按公布到千分位的数值直接查档。","",
           "席位净增仍用百分点。原三日与新增任务各占一半，混合队和已有同阶诗人的队伍各占一半。先核算交付，再按阶段参照和经验证的高档资格换算定档分。[校准结论与反例](../2026-11-30-composite-score.md) · [规则、权重与档界](protocol.md) · [全部未截断贡献及复投](scores.csv) · [上一版席位分报告](../official-subclass-trial/weighted-overall-preview.md)","",
           "## 第一部分 · 13 个基础职业","","| 职业（按英文名） | T1（1–4 级） | T2（5–10 级） | T3（11–16 级） | T4（17–20 级） |",
           "|---|---:|---:|---:|---:|"]
    for cls,cn in sorted(CLASSES.items()):
        cells=[mark(data[cls,t]) for t in TIERS]
        lines.append(f"| [{cn} {cls}](../base-class-trial/sheets/{cls}.md) | "+" | ".join(cells)+" |")
    comparisons="、".join(f"[{s.cn.removesuffix('（EGW）')}](../official-subclass-trial/reviews/{slug(s)}.md)" for s in SUBS.values() if s.source=="EGW")
    lines+=["","## 第二部分 · 官方子职按综合定档分排列","",
            f"每阶 {len(official)} 个第一方子职。按综合定档分降序，公布分相同即并列，同分行按英文身份排列。右侧保留原综合候选、原三日席位分及扩展日程后的净增。EGW 的{comparisons}另列对照。","",
            "[T1](#t1) · [T2](#t2) · [T3](#t3) · [T4](#t4)"]
    for t in TIERS:
        ordered=sorted((data[k,t] for k in official),key=lambda r:(-Decimal(r["综合定档分"]),r["身份"].casefold()))
        vals=[float(r["综合定档分"]) for r in ordered];dist=Counter(r["新档"] for r in ordered)
        lines+=["",f"### T{t}","",f"范围 {min(vals):.3f}–{max(vals):.3f}，中位数 {median(vals):.3f}。分布为"+"、".join(f"{g} {dist[g]}" for g in reversed(GRADES) if dist[g])+"。","",
                "| 名次 | 职业 | 子职（来源） | 试算档（综合定档分） | 原综合档 | 原席位净增 | 扩展席位净增 |",
                "|---:|---|---|---:|---:|---:|---:|"]
        previous=None
        for pos,r in enumerate(ordered,1):
            v=Decimal(r["综合定档分"]);s=SUBS[r["身份"]]
            if v!=previous:rank=pos;previous=v
            lines.append(f"| {rank} | {r['职业']} | [{s.cn}（{s.source}）](../official-subclass-trial/reviews/{slug(s)}.md) | {mark(r)} | {r['原综合档']} | {float(r['原三日净增pp']):.4f} | {float(r['扩展净增pp']):.4f} |")
    md(HERE/"index.md",lines)
    return data


def findings(data):
    off=[r for r in data.values() if r["范围"]=="官方子职"]
    validation={(r["模型"],int(r["Tier"])):r for r in rows(HERE/"validation.csv")}
    lines=["# 从席位净增到综合定档分","",
           "11 月 30 日。本次试算覆盖 13 个底盘、136 个第一方子职及 3 个 EGW 对照，四阶共 608 格。每格有一个能直接查出档位的数，另存原席位分、扩展日程净增、资格、各参照及条件变化。[主职总表和四张子职表](overall-score-trial/index.md) · [逐格原值](overall-score-trial/scores.csv)","",
           "## 各阶结果","","| 阶段 | 原档相同 | 上升 | 下降 | 复投同档 | 改用整职留出参数仍与发布档相同 |","|---|---:|---:|---:|---:|---:|"]
    for t in TIERS:
        block=[r for r in off if int(r["Tier"])==t];x=[int(r["相对旧档"]) for r in block]
        lines.append(f"| T{t} | {x.count(0)} | {sum(v>0 for v in x)} | {sum(v<0 for v in x)} | {sum(r['新档']==r['复投档'] for r in block)}/136 | {sum(r['新档']==r['留职档'] for r in block)}/136 |")
    t3=[r for r in off if r["Tier"]=="3" and r["新档"]=="S+"]
    lines+=["","## T3 的共同底盘","",
            f"T3 共有 {len(t3)} 个第一方 S+，职业分布为"+"、".join(f"{k} {v}" for k,v in Counter(r["职业"] for r in t3).most_common())+
            f"。把相应职业整组从档心拟合数据中移出后，其中 {sum(r['留职档']=='S+' for r in t3)} 个仍为 S+。T3 的旧 S+ 只有同一职业的样本，本阶 S+ 下界仍属外推。","",
            "对牧师另做同卡撤除。每次拿掉指定资源后，人物都能重新选择其他合法行动。下表的净增只针对守闸与后续解封的一整个任务，单位为百分点。右列只检验「守闸兼任」这一项高档资格。","",
            "| T3 守闸可用资源 | 无子职牧师净增 | 暮光领域净增 | 16 个领域中仍凭守闸过线 |","|---|---:|---:|---:|"]
    ablated=defaultdict(lambda:defaultdict(list))
    for r in rows(HERE/"cleric-guard-ablation.csv"):ablated[r["干预设置"]][r["身份"]].append(r)
    for kind,identities in ablated.items():
        counts={k:sum(r["兼任过线"]=="True" for r in records) for k,records in identities.items()}
        center=lambda k:mean(float(r["守闸两队净增pp"]) for r in identities[k])
        lines.append(f"| {kind} | {center('Cleric'):.3f} | {center('Cleric/Twilight Domain/TCE'):.3f} | {sum(v>=4 for k,v in counts.items() if k!='Cleric')} |")
    both=ablated["两者均关闭"]
    remaining=[name(k) for k,records in both.items() if k!="Cleric" and sum(r["兼任过线"]=="True" for r in records)>=4]
    lines+=["","同时关闭两项后，仍能在多数等级凭守闸过线的领域为"+"、".join(remaining)+"。撤除只发生在守闸与当场后续支付，其余任务及整个职业的其他高档证据仍各自评价。[408 条逐级撤除记录](overall-score-trial/cleric-guard-ablation.csv)"]
    lines+=["","先导计算一度让全部 16 个领域都凭守闸过线。最终按每次代受伤害实际检验专注，计入专注中断后无法继续交付的主动作，并检查狂暴的附赠与专注冲突。当前 T3 的 S+ 及其各自见证为"+"、".join(f"{r['名称']}（{r['高档见证']}）" for r in t3)+"。"]
    lines+=["","## 同分子职怎样分开","","| T4 完整角色 | 原综合档（原席位净增） | 扩展净增 | 新档（定档分） | 当前高档资格上限 |","|---|---:|---:|---:|---:|"]
    keys=("Cleric/Forge Domain/XGE","Cleric/Twilight Domain/TCE","Cleric/Peace Domain/TCE","Paladin/Oath of the Watchers/TCE","Wizard/Chronurgy Magic/EGW")
    for k in keys:
        r=data[k,4]
        lines.append(f"| {r['名称']} | {r['原综合档']}（{float(r['原三日净增pp']):.4f}） | {float(r['扩展净增pp']):.4f} | {mark(r)} | {r['资格上限']} |")
    lines+=["","旧三日两队各自也分不开锻造和暮光。新题让同一施救人守完五轮再去解封，持有一枚高环位的价值取决于下一步是否真正需要它。以下是集中站位、全员受光耀波的 18 级人物卡加权结果，列中均为概率。","",
            "| 单人到岗 | 五轮无人曾倒下 | 终场四人能行动 | 仍可交付的主动作份额 | 最后一枚常规位未用且本人仍在 | 第六轮解封 |","|---|---:|---:|---:|---:|---:|"]
    for r in rows(HERE/"ward-levels.csv.gz"):
        if r["身份"] in keys[:2] and (r["等级"],r["危险"],r["站位"],r["火力"],r["保留主动作和专注"])==("18","光耀","集中","齐射","0"):
            lines.append("| "+name(r["身份"])+" | "+" | ".join(f"{100*float(r[k]):.2f}%" for k in ("全员连续留岗","终场全员可行动","主动作交付","常规位未动用","后续解封达成"))+" |")
    components=defaultdict(dict)
    for r in rows(HERE/"components.csv.gz"):
        if r["Tier"]=="4" and r["身份"] in keys[:2]:components[r["身份"]][r["任务"]]=float(r["对扩展分的贡献pp"])
    differences={k:v-components[keys[0]][k] for k,v in components[keys[1]].items()}
    leading=sorted(differences,key=lambda k:-abs(differences[k]))[:4]
    lines+=["","在相同的全阶任务权重下，暮光相对锻造的最大几项贡献差为"+"、".join(f"{k} {differences[k]:+.3f} pp" for k in leading)+"。原三日同值，实际总差可从贡献表直接加回。[逐项贡献](overall-score-trial/components.csv.gz) · [守闸逐级结果](overall-score-trial/ward-levels.csv.gz) · [逐级高档见证](overall-score-trial/residual-levels.csv.gz)","",
            "守闸在先导测算中只检查当场留岗，预警时花掉最高位和用一次引导便容易看成相同成果。加入第六轮解封后，剩余位按真实的检定、解除环阶与普通手艺折算。高档资格则让双方都单独为防护重新选行动，分散集火改打远岗，再与其他职业的同价可行替代比较。","",
            "## 跨职业验证","","每折把一个基础职业及其全部第一方子职的四阶旧字母一并移走。评测对象的原字母只用于事后对照。每格写作「与旧档完全相同／相差至多一档」，分母均为 136。","",
            "| 用来预测的输入 | T1 | T2 | T3 | T4 |","|---|---:|---:|---:|---:|"]
    for model in ("旧三日","旧三日与同一资格","扩展任务","扩展任务与资格"):
        lines.append("| "+model+" | "+" | ".join(f"{validation[model,t]['完全同档']}／{validation[model,t]['相差至多一档']}" for t in TIERS)+" |")
    for model in ("旧三日","扩展任务与资格"):
        vals=[validation[model,t] for t in TIERS];agree=sum(int(r["完全同档"]) for r in vals)
        near=sum(int(r["相差至多一档"]) for r in vals)
        lines+=["",f"{model}在 544 个留出观测中有 {agree} 个复现旧字母，{near} 个落在旧字母相邻一档以内。"]
    rep=[r for r in off if r["新档"]!=r["复投档"]]
    styles=[r for r in off if int(float(r["桌风最低分"])//STEP)!=int(float(r["桌风最高分"])//STEP)]
    size=max(abs(float(r["扩展净增pp"])-float(r["独立扩展净增pp"])) for r in off)
    lines+=["",f"守闸主测和协同精确解使用同样的规则。守闸以 128 次筛选、2,048 次独立确认，复核另换种子，用 256／4,096 次重新选招并确认。固定同一刻度后，独立复投中 {len(rep)} 个第一方阶段格改变字母，扩展净增最大相差 {size:.4f} 个百分点。改变参照战斗比重、可否分线或三日占比时，有 {len(styles)} 个第一方阶段格跨线。前者检查骰流，后者度量桌风。[各折与样本](overall-score-trial/holdout.csv) · [换权和复投](overall-score-trial/sensitivity.csv.gz)"]
    if rep:lines+=["","复投跨线："+ "、".join(f"{r['名称']} T{r['Tier']} {r['新档']}→{r['复投档']}" for r in rep)+"。"]
    lines+=["","## 修回原单项的规则","","魔炮师 9 级「高爆炮台」给防御者的临时生命增加 1d8。原规则登记已修为 2d8 加智力修正，原生存、队友防护、日程与规则证据均按该改动重编。15 级起两炮可受同一附赠指挥，守闸中各炮实际移动，临时生命取高。正式伤害原已计入 9 级火力和 15 级双炮。[同版中文原文](../../DND5e_chm/艾伯伦：奇械锻炉/第一章/魔炮师.htm) · [原单项的新旧分数](overall-score-trial/protector-correction.csv)",""]
    repaired=[r for r in rows(HERE/"protector-correction.csv") if r["旧缺口补足分"]!=r["修正缺口补足分"]]
    lines.append("实际改变的原功能格有 "+str(len(repaired))+" 个，"+"、".join(f"T{r['Tier']} {r['分项']} {float(Fraction(r['旧缺口补足分'])):.2f}→{float(Fraction(r['修正缺口补足分'])):.2f}" for r in repaired)+"。")
    psi=[r for r in rows(HERE/"psi-correction.csv") if r["旧试读档"]!=r["修正试读档"]]
    lines+=["","灵能武士「庇护力场」也须跟随灵能骰表。原防护分支一直取 d6，现已在 5／11／17 级换为 d8／d10／d12。实际换档为 "+
            "、".join(f"T{r['Tier']} {r['分项']} {float(Fraction(r['旧缺口补足分'])):.2f}（{r['旧试读档']}）→{float(Fraction(r['修正缺口补足分'])):.2f}（{r['修正试读档']}）" for r in psi)+
            "。[同版中文原文](../../DND5e_chm/玩家手册2024/角色职业/战士/灵能武士.htm) · [各阶配对原值](overall-score-trial/psi-correction.csv)"]
    lines+=["","## 如何使用这一版","","新分回答在既定参照任务和可替代条件下，一个完整席位能多交付多少，以及有没有常见、跨等级、能并行的高档证据。综合字母旧评中的单轴极限、桌面裁定与昂贵部署仍可在各职业原页查看。超出校准样本覆盖的端点属于外推，S++ 现有的双重检验也只覆盖已经明确同时付款的一类组合。已有两项很强的资源、但它们靠同一动作或同一个高环位时，需要新的同日测量才能取得双证。",
            "","当前刻度适合比较同一套题下的创作改动。诊断私设时，可以先核对相对本职改变了哪个实际任务、这种净增能覆盖该阶几级、替代者能否同价完成，再读表中的定档分。相邻档校准对已有字母的符合程度与桌风敏感性一并公开。[评分口径与程序入口](overall-score-trial/protocol.md) · [每个档界的支撑范围](overall-score-trial/bands.csv) · [本批输入与程序指纹](overall-score-trial/sources.csv)"]
    md(NOTES/"2026-11-30-composite-score.md",lines)


if __name__=="__main__":
    sources()
    panels()
    findings(overall())
