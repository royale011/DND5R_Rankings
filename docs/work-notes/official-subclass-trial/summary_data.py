"""把正式对照、归因与官方样本分布写回本批工作单。"""
from fractions import Fraction as F
from collections import Counter,defaultdict
from sourcebook import HERE,BASE,ROOT,read
from common import CLASSES
from publish_trial import DAMAGE
from seat_score import grade_with_score,weighted_score

def n(x):return float(F(x))
def fmt(x):return f"{n(x):.3f}"
def change(x):
    value=n(x)
    if abs(value)<1e-12:return "0.000"
    return format(value,"+.2g" if abs(value)<.0005 else "+.3f")
def marked(path,body,tag):
    start="<!-- "+tag+" -->";end="<!-- /"+tag+" -->"
    text=path.read_text("utf-8");content=start+"\n"+"\n".join(body).strip()+"\n"+end
    if start in text:
        before,rest=text.split(start,1);_,after=rest.split(end,1);text=before+content+after
    else:text=text.rstrip()+"\n\n"+content+"\n"
    path.write_text(text,"utf-8",newline="\n")

def density_check():
    from dpr.rank_density import fit,read_points,calibration_inputs,group_for,letter
    original=read_points(calibration_inputs())
    now=[p for p in read_points(HERE.parent/"dpr-class-matrix/official/tiers.csv") if p.scope=="官方子职"]
    current_ids={p.who for p in now}
    frozen=fit(original)
    prior=fit([p for p in original if p.who in current_ids])
    updated=fit(now)
    historical=("补测前的数据能复原现行档线。" if prior==frozen else "仅改变定线时的身份范围也会移动部分下界。")
    before,lo,hi=frozen
    after,new_lo,new_hi=updated
    shifts=[abs(a-b) for group in after for a,b in zip(before[group],after[group]) if a!=b]
    changed=sum(letter(p.score,before[group_for(p.lane,p.tier)],lo,hi)!=
                letter(p.score,after[group_for(p.lane,p.tier)],new_lo,new_hi) for p in now)
    return (f"另用现役的 {len(current_ids)} 个第一方身份检验定线敏感性。{historical}"
            f"换入新实值后，密度算法建议移动 {len(shifts)} 处表内下界，其中通用范围与 T4 远程范围共用的 B 线在两张表各出现一次。"
            f"最大位移 {max(shifts,default=0):.2f} 个百分点。若同时更换量尺，{len(now):,} 个第一方分项中另有 {changed} 个会改显示字母。"
            "本批沿用 v2.3，使上表的升档都能归因到奇械师自己的实值变化。"
            "[当前量尺的原始样本](dpr-rank-density-v23/calibration-inputs.csv)")

def build():
    changes=read(HERE/"elemental-changes.csv");sens=read(HERE/"elemental-sensitivity.csv");cost=read(HERE/"elemental-costs.csv")
    dirn=lambda r:(r["身份"],r["Tier"],r["分项"])
    ch={dirn(r):r for r in changes};ss={dirn(r):r for r in sens};cc={dirn(r):r for r in cost}
    result=["## 正式数值与换档","","字母按原 dpr-v2.3 未舍入值查表。下表每一格为本轮无子职奇械师有效削血百分比，括号中的箭头只在跨档时出现。","","| 分项 | T1 | T2 | T3 | T4 |","|---|---:|---:|---:|---:|"]
    for axis in DAMAGE:
        cells=[]
        for t in range(1,5):
            r=ch["Artificer",str(t),axis];grade=r["新档"] if r["新档"]==r["旧档"] else r["旧档"]+"→**"+r["新档"]+"**"
            cells.append(f"{fmt(r['新实值%'])}% {grade}")
        result.append("| "+axis+" | "+" | ".join(cells)+" |")
    by=defaultdict(list)
    for r in changes:
        if r["新档"]!=r["旧档"]:by[r["对象"]].append(f"T{r['Tier']} {r['分项']} {r['旧档']}→{r['新档']}")
    result+=["",f"底盘加六个子职共 **{len(changes)}** 格，其中 **{sum(len(v) for v in by.values())}** 格换档。其他第一方与 EGW 的逐级、阶段、队友分解和既有固定配置均通过同值检查。","","| 身份 | 实际换档 |","|---|---|"]
    for name in dict.fromkeys(r["对象"] for r in changes):result.append("| "+name+" | "+("，".join(by[name]) or "本轮六项各阶段均在原档")+" |")
    result+=["","[每个旧值、新值与差量](official-subclass-trial/elemental-changes.csv) · [正式总表](dpr-class-matrix/official/ranks.md) · [正式奇械师依据](dpr-class-matrix/official/review-evidence/Artificer.md)","","## 占用方案、冷启动和一小时时限各占多少","","单位为阶段有效削血的百分点，已经乘以相应等级和 1/6 的采用份额。机会成本取同一配置撤去额外部署后的成对差。第三列是新方案在战中支付启动动作后增加的伤害，第四列再加入事前预警及首场存活，同时扣掉旧方案原有的准备收益。**总净变 = 战中启动净赚 + 预警及跨场留存净赚 − 放弃旧方案成本**。","","| 无子职 | 放弃旧方案成本 | 战中启动净赚 | 预警及跨场留存净赚 | 总净变 |","|---|---:|---:|---:|---:|"]
    for t,axis in ((2,"远程范围"),(3,"近距持续"),(3,"远程范围"),(4,"近距持续"),(4,"远程持续"),(4,"近距爆发"),(4,"远程范围")):
        r=cc["Artificer",str(t),axis];result.append(f"| T{t} {axis} | "+" | ".join(change(r[k]) for k in ("放弃旧方案成本pp","冷启动净赚pp","预警与跨场留存净赚pp","总净变pp"))+" |")
    result+=["","| T4 无子职，固定其他条件 | 同预警、隔 20 分钟 | 同预警、隔 90 分钟 | 采用 1/12 | 采用 1/3 |","|---|---:|---:|---:|---:|"]
    for axis in DAMAGE:
        r=ss["Artificer","4",axis]
        result.append("| "+axis+" | "+" | ".join(f"{fmt(r[k+'%'])}% {r[k+'档']}" for k in ("同预警，间隔20分钟","同预警，间隔90分钟","采用率1/12","采用率1/3"))+" |")
    both=ss["Artificer","3","近距持续"];early=ss["Artificer","2","远程范围"]
    def scenario(row,name):return f"{fmt(row[name+'%'])}%（{row[name+'档']}）"
    result+=["",f"在 T3，保持其他条件相同，把两战间隔从 20 分钟延至 90 分钟，底盘近距持续从 {scenario(both,'同预警，间隔20分钟')}降至 {scenario(both,'同预警，间隔90分钟')}。T2 远程范围则尤其依赖预警。两场都从零准备动作开战时，同样两种间隔依次得到 {scenario(early,'临场且隔20分钟')}和 {scenario(early,'临场且隔90分钟')}。"]
    result+=["","[全部身份与比例敏感性](official-subclass-trial/elemental-sensitivity.csv) · [成本分账](official-subclass-trial/elemental-costs.csv) · [临近满一小时逐件过期](official-subclass-trial/elemental-clock.csv)"]
    art=ch["Artificer/Artillerist/EFA","3","远程范围"]
    highest=read(HERE/"elemental-ceiling-retest.csv")[0]
    result+=["",f"魔炮师 T3 远程范围由 **{fmt(art['旧实值%'])}%** 到 **{fmt(art['新实值%'])}%**，显示 {art['新档']}。全官方独立上界使用原先的种子 394221、32,768 次，结果为 **{fmt(highest['新独立复测%'])}%**。独立表内旧常规配置照原验证保留，新增元素配置按新的实际取得份额参与。[独立上界与种子](dpr-class-matrix/official/ceiling-check.csv) · [各等级的复核](official-subclass-trial/elemental-ceiling-levels.csv)"]
    tests=[]
    for p in sorted(HERE.glob("boundary-*.csv")):
        tests.extend(read(p))
    if tests:
        result+=["","| 独立骰流的临界格 | 正式原值 | 独立复投 | 两次显示 |","|---|---:|---:|---|"]
        for r in tests:
            name=ch[dirn(r)]["对象"]
            result.append(f"| {name} T{r['Tier']} {r['分项']} | {n(r['正式值%']):.5f}% | {n(r['独立复投%']):.5f}% | {r['正式档']}／{r['复投档']} |")
        result+=["","独立复投用另一随机种子及更高样本数，只替换本轮新增的固定元素配置。原来未改动的逐级输入保持相同。"]
    shifts=read(HERE/"elemental-adoption-boundaries.csv")
    first=next(r for r in shifts if (r["身份"],r["Tier"],r["分项"],r["档线"])==("Artificer","2","远程范围","B-"))
    result+=["",f"在相同的时间及存活条件下，T2 无子职远程范围只须已有资格的 10 级角色中约 **{100*n(first['合格等级所需采用份额']):.2f}%** 选择这条路线，就会越过 12.50% 的 B− 线。5–9 级没有预支这个收益。其他分项的临界采用率也按固定人物先选构筑、然后才揭示遭遇的顺序计算。[各档所需采用率](official-subclass-trial/elemental-adoption-boundaries.csv)"]
    result+=["",density_check()]
    bef=read(HERE/"artificer-seat-before.csv");aft=read(BASE/"seat-days.csv")
    result+=["","## 奇械师四阶试评与全官方分布","","追缴日在晨间事务后只有一场夜战。这里直接使用功能卡真正配有的宝石、火盆及后期的熏炉。若预警到来时还在启动窗口，可分派到两道门。晨间启动而于夜间过期的元素不能出手。","","| Tier | 混合队对普通替补，校正前→后（pp）| 诗人队对普通替补，校正前→后（pp）| 综合候选（校正后加权总分） |","|---|---:|---:|---:|"]
    basegrades=read(BASE/"overall-candidates.csv")
    def seat(rows,t,s):
        return next(n(r["席位净增pp"]) for r in rows if (r["职业"],r["Tier"],r["队伍"],r["装备"],r["战斗权重%"],r["起始剩余槽方案"],r["日程"])==("奇械师",str(t),s,"中心","60","1","三日等值"))
    for t in range(1,5):
        row=next(r for r in basegrades if r["职业"]=="奇械师" and r["Tier"]==str(t))
        grade=grade_with_score(row["综合候选"],weighted_score(row["混合净增pp"],row["诗人队净增pp"]))
        result.append(f"| T{t} | "+" | ".join(f"{seat(bef,t,s):+.2f} → {seat(aft,t,s):+.2f}" for s in ("混合队","同阶诗人队"))+" | "+grade+" |")
    allrows=read(HERE/"tiers.csv");official=[r for r in allrows if r["范围"]=="官方子职"]
    functions=[r for r in official if r["单位"]!="有效削血%"]
    state=Counter(r["记录类型"] for r in functions)
    negative=sum(F(r["差量"])<0 for r in functions)
    changed_grades=sum(r["底盘档"]!=r["子职档"] for r in functions)
    result+=["",f"第一方共有 **{len(official):,}** 个阶段分项。六项直接引用正式 DPR，另外 **{sum(state.values()):,}** 个功能格中，**{state['引用底盘']:,}** 个直接继承，**{state['同题复核同值']:,}** 个重开同题后仍同值，**{state['已测差量']:,}** 个未舍入实值有变化。其中有 **{negative}** 个负差，按现有试读线共有 **{changed_grades}** 个功能格改变字母。另存三个 EGW 身份的 204 个阶段格。每张子职页都附有四阶综合候选及两套队伍的实测。","","[139 张子职页与职业入口](official-subclass-trial/index.md) · [全部实值](official-subclass-trial/tiers.csv) · [第一方功能分布及临界密度](official-subclass-trial/functional-distribution.csv)"]
    marked(HERE.parent/"2026-11-30-official-subclass-deltas.md",result,"measured-results")
    return state

if __name__=="__main__":print(build())
