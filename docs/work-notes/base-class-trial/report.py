"""从原始数值与席位证据发布试评。备选分档只写标准输出，不接触原始文件。"""
import argparse
from collections import Counter
from statistics import median
from common import *
from judgments import JUDGMENTS
from panels import AXES
from cards import Card,attributes,SKILLS
from corpus import variants
from gear import native_items,ITEMS
from days import SHELLS,DAYS
from seat_score import SCORE_COLUMN,grade_with_score,weighted_score,composite_label,supplementary_panel

def markdown(rel,body,verify):
    path=HERE/rel;body=body.strip()+"\n"
    if verify:
        assert path.read_text("utf-8")==body,rel
    else:
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(body,"utf-8",newline="\n")


def number_display(score):
    value=float(score)
    return format(value,".2g" if 0<abs(value)<.005 else ".2f")

def display(rows,cuts):
    if cuts:
        if len({r for r,v in cuts})!=len(cuts) or any(v<=0 for r,v in cuts) or any(a<=b for (_,a),(_,b) in zip(cuts,cuts[1:])):
            raise ValueError("独立候选档需要唯一标记与严格递减的正下界")
    for x in rows:
        a=F(x["实值"])
        grade=x["试读档"]
        if cuts and x["单位"]!="有效削血%" and a>0:grade=next((r for r,v in cuts if a>=v),"E-")
        yield [x["职业"],x["Tier"],x["分项"],x["单位"],x["实值"],number_display(a),grade,x["证据"]]


def conditional(cls,t):
    facts=[]
    if cls=="Artificer" and t>=3:facts.append("14 级起，仿制传送头盔的八岗急行满足条件 EX。立墙、元素与储法分别保留实测，不叠入该结论。详见[同预算对照](../artificer.md)。")
    if cls=="Artificer" and t==2:facts.append("10 级起元素宝石与后来的珍稀器具使用正式两战库存。启动者之后的元素行动可进入持续和范围，单体爆发仍看本人回合。[正式六项换档与仿制成本](../../2026-11-30-official-subclass-deltas.md)。")
    if cls=="Artificer" and t==2:facts.append("10 级元素宝石只占本阶六级中的一级。两只直接召出的元素与另用一件余物转变出的第三只，各自要付启动动作。")
    if t==4 and cls in ("Wizard","Bard"):facts.append("选到 AU 回望术、持 500 GP 沙漏且有明确时地时，可重建已销毁证据的可见事件，登记为具名情报条件 EX。两张成长卡的取得时点不同。")
    if t==4 and cls in ("Cleric","Druid","Paladin","Ranger","Artificer","Bard"):
        facts.append("19 级起另选学派宗师之恩惠，可用本职表的一环疗伤术取得战间反复治疗。德鲁伊或游侠还可另选咒法与神莓术。它们需要相应学派及具体专长，按具名条件引用。")
    if t>=2 and cls=="Cleric":facts.append("神圣干预自 10 级开放。提前分日为固定地点设置守卫刻纹与连续任务中的短休恢复，各按真实前置与受益者另查。")
    return facts


def build(verify):
    rows=read(HERE/"base-scores.csv");st=read(HERE/"seat-days.csv")
    indexed={(r["职业"],int(r["Tier"]),r["分项"]):r for r in rows}
    dd={(r["职业"],int(r["Tier"]),r["队伍"],int(r["战斗权重%"]),int(r["起始剩余槽方案"]),r["装备"],r["日程"]):r for r in st}
    axes=tuple(dict.fromkeys(r["分项"] for r in rows))
    assert len(axes)==17 and len(indexed)==884 and set(JUDGMENTS)==set(CLASSES)
    med=[];seats=[];cards=[];links=[];bridge=[]
    for t in range(1,5):
        for axis in axes:
            subject=[indexed[c,t,axis] for c in CLASSES.values()]
            vs=sorted(F(x["实值"]) for x in subject)
            gaps=sorted(((b-a,a,b) for a,b in zip(vs,vs[1:])),reverse=True)
            med.append([t,axis,len(vs),vs[0],min((x for x in vs if x>0),default=""),median(vs),vs[-1],
                        sum(v==0 for v in vs),sum(v<0 for v in vs),stable(Counter(r["试读档"] for r in subject)),
                        " / ".join(f"{float(a):.3f}–{float(b):.3f}" for gap,a,b in gaps[:2] if gap)])
    for cls,cn in CLASSES.items():
        lines=[f"# {cn} · 无子职四阶试评","",f"普通分项读数采用同一分母。六项 DPR 是有效削血百分比；功能项是相对同装备替补的缺口补足分。0 表示本组没有净增，负值保留。条件 EX 按具名任务另列。 [职业原文](../../../../{cnpage(cls)}) · [本职资源与互动](../resources.md) · [本职 DPR 核算](../../dpr-class-matrix/official/review-evidence/{cls}.md)","",
               "| 分项 | T1 | T2 | T3 | T4 |","|---|---:|---:|---:|---:|"]
        for ax in axes:
            cells=[]
            for t in range(1,5):
                r=indexed[cn,t,ax];grade=r["试读档"]
                cells.append(f"{number_display(F(r['实值']))} · {grade}"+("〔条件 EX〕" if r["证据"] else ""))
            lines.append("| "+ax+" | "+" | ".join(cells)+" |")
        lines+=["","## 综合席位","","原三日中两队各自与本队的普通替补比较，战斗占 60%、战斗外占 40%，中心日程余一枚可用位。第一列数字是两队等权净增的百分点。三日版另用扩展任务和高档资格换算定档分，每档 5 分。[最终综合总表](../../tier-adventure-days/field-trial/index.md) · [只换冒险日的总表](../../tier-adventure-days/trial/index.md) · [三日版口径](../../overall-score-trial/index.md)","","| Tier | 原综合候选（三日净增） | 三日版档（综合定档分） | 混合队净增 | 诗人队净增 | 原候选的席位理由 |","|---|---:|---:|---:|---:|---|"]
        grades=[]
        for t,(rank,note) in enumerate(JUDGMENTS[cls],1):
            def seat(shell,w=60,rich=1,stock="中心",day="三日等值"):
                return float(dd[cn,t,SHELLS[shell],w,rich,stock,day]["席位净增pp"])
            mixed,full=seat(0),seat(1)
            score=weighted_score(mixed,full)
            label=grade_with_score(rank,score)
            grades.append(label)
            seats.append([cn,t,rank,mixed,full,seat(0,40),seat(0,75),seat(1,40),seat(1,75),seat(0,rich=2),seat(1,rich=2),note,score])
            lines.append(f"| T{t} | **{label}** | **{composite_label(cls,t,rank,score)}** | {mixed:+.2f} | {full:+.2f} | {note} |")
        lines+=["","## 哪种条件改变结果","","| Tier | 混合队战斗 40%／75% | 诗人队战斗 40%／75% | 完全无外部配发，两队 | 多留一枚可用位，两队 |","|---|---:|---:|---:|---:|"]
        for t in range(1,5):
            pairs=((seat(0,40),seat(0,75)),(seat(1,40),seat(1,75)),(seat(0,stock="无相关配发"),seat(1,stock="无相关配发")),(seat(0,rich=2),seat(1,rich=2)))
            lines.append("| T"+str(t)+" | "+" | ".join(f"{a:+.2f}／{b:+.2f}" for a,b in pairs)+" |")
        facts=list(dict.fromkeys(x for t in range(1,5) for x in conditional(cls,t)))
        for t in range(1,5):
            extra=[f"{ax}：{indexed[cn,t,ax]['证据']}" for ax in axes[:6] if indexed[cn,t,ax]["证据"]]
            if extra:facts.append("T"+str(t)+" DPR 条件 EX。"+"；".join(extra)+"。")
        if facts:lines+=["","## 具名条件","",*["- "+x for x in facts]]
        lines+=["","[逐条件长表](../base-sensitivity.csv) · [成长路线条件值](../base-builds.csv) · [日程与队伍净增](../seat-days.csv) · [已核实的跨书组合](../../functional-pilot/interactions.md) · [返回总表](../index.md)"]
        lines+=supplementary_panel(cls)
        markdown("sheets/"+cls+".md","\n".join(lines),verify)
        links.append(f"| [{cn}](sheets/{cls}.md) | "+" | ".join(grades)+" |")
        for lv in LEVELS:
            for var,prob in variants(cls,lv):
                c=Card(cls,lv,variant=var)
                cards.append([cn,lv,c.t,var,prob,"/".join(map(str,attributes(cls,lv,c.feat_at))),c.hp,c.ac,c.dc,
                              " / ".join(c.known)," / ".join(ITEMS[k] for k in native_items(cls,lv,var)),c.stored(),SKILLS[cls]])
    for old in read(PILOT/"complete/weighted-aspects.csv"):
        r=indexed[old["职业"],2,old["分项"]]
        bridge.append([old["职业"],old["分项"],old["实值"],r["实值"],float(F(r["实值"])-F(old["实值"])),
                       "相同正式DPR行" if r["单位"]=="有效削血%" else "共同任务扩展，含人物／装备与地形变更"])
    publish("official-distribution.csv","Tier 分项 独立底盘数 最小 最低正值 中位 最大 零个数 负个数 当前试读档分布 最大两个样本间隙".split(),med,verify)
    publish("overall-candidates.csv",[*"职业 Tier 综合候选 混合净增pp 诗人队净增pp 混合40 混合75 诗人40 诗人75 多一枚位混合 多一枚位诗人 席位依据".split(),SCORE_COLUMN],seats,verify)
    publish("career-cards.csv","职业 等级 Tier 路线 概率 力敏体智感魅 HP AC无外配 资源DC 普通常备 职业仿制 储法 技能选择清单".split(),cards,verify)
    publish("t2-bridge.csv","职业 分项 11月29日实值 本轮实值 差值 原因".split(),bridge,verify)
    markdown("index.md","\n".join(["# 十三个基础职业 · 四阶试评","","每张单页保留六项 DPR、十一项功能、四个综合席位候选及敏感性。括号内为两队各占一半的席位净增总分，1 分等于 1 个百分点。普通功能档采用当前试读映射，分布统计每个职业每阶只占一个观测。[最终综合总表](../tier-adventure-days/field-trial/index.md) · [只换冒险日的总表](../tier-adventure-days/trial/index.md) · [三日版总表](../overall-score-trial/index.md) · [三日净增排序](../official-subclass-trial/weighted-overall-preview.md)","","| 职业 | T1 | T2 | T3 | T4 |","|---|---:|---:|---:|---:|",*links,"","[本轮判读](../2026-11-30-base-class-four-tiers.md) · [规则与资源清单](resources.md) · [物品配发和组合](equipment.md) · [奇械师的专项复核](artificer.md) · [共同题与权重](protocol.md)","","[884 个分项原值](base-scores.csv) · [52 个席位](overall-candidates.csv) · [逐职业成长卡](career-cards.csv) · [四阶分布](official-distribution.csv) · [与上次试评的 68 项对照](t2-bridge.csv)"]),verify)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--check",action="store_true");p.add_argument("--bands",type=Path);a=p.parse_args()
    if a.bands:
        cuts=[(r["档"],F(r["下界"])) for r in read(a.bands)]
        if not cuts:raise ValueError("空档线")
        writer=csv.writer(sys.stdout,lineterminator="\n")
        writer.writerow(["职业","Tier","分项","单位","原始数","显示值","替代显示","条件EX"])
        writer.writerows(display(read(HERE/"base-scores.csv"),cuts))
    else:build(a.check)
