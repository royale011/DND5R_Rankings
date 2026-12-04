"""两种队伍各占一半，以完整席位相对普通替补的净增计分。"""
from decimal import Decimal
import csv
from functools import lru_cache
from pathlib import Path


SCORE_COLUMN = "两队等权总分pp"
SCORE_PRECISION = Decimal("0.000000001")


def weighted_score(mixed_gain, bard_gain):
    # 各队的三日净增已含战斗与战斗外权重。去掉浮点汇总末位的数值噪声。
    mean_gain = (Decimal(str(mixed_gain)) + Decimal(str(bard_gain))) / 2
    return mean_gain.quantize(SCORE_PRECISION)


def grade_with_score(grade, score):
    return f"{grade}（{Decimal(score):.4f}）"


@lru_cache(None)
def composite_rows():
    path=Path(__file__).resolve().parent.parent/"overall-score-trial/scores.csv"
    if not path.is_file():return {}
    with path.open(encoding="utf-8-sig",newline="") as stream:
        return {(r["身份"],int(r["Tier"])):r for r in csv.DictReader(stream)}


def composite_label(key,tier,old_grade,old_score):
    row=composite_rows().get((key,tier))
    if not row or row["原综合档"]!=old_grade or abs(Decimal(row["原三日净增pp"])-Decimal(old_score))>SCORE_PRECISION:
        return "待复核"
    return f"{row['新档']}（{Decimal(row['综合定档分']):.3f}）"


@lru_cache(None)
def adventure_rows():
    path=Path(__file__).resolve().parent.parent/"tier-adventure-days/trial/scores.csv"
    if not path.is_file():return {}
    with path.open(encoding="utf-8-sig",newline="") as stream:
        return {(r["身份"],int(r["Tier"])):r for r in csv.DictReader(stream)}


def adventure_panel(key):
    data=adventure_rows()
    if (key,1) not in data:return []
    lines=["","## 分阶段冒险日综合定档","","每阶五种完整任务占一半，混合队与同阶诗人队等权。净增是相对同队替补的交付百分点。[完整排序与重测口径](../../tier-adventure-days/trial/index.md)","",
           "| 阶段 | 综合档（定档分） | 五日净增 | 含其余岗位的净增 | 三日版档（分） |","|---|---:|---:|---:|---:|"]
    for t in range(1,5):
        r=data[key,t]
        lines.append(f"| T{t} | **{r['综合档']}（{float(r['综合定档分']):.3f}）** | {float(r['新五日净增pp']):+.2f} | {float(r['新扩展净增pp']):+.2f} | {r['上轮档']}（{float(r['上轮分']):.3f}） |")
    return lines


@lru_cache(None)
def field_rows():
    path=Path(__file__).resolve().parent.parent/"tier-adventure-days/field-trial/scores.csv"
    if not path.is_file():return {}
    with path.open(encoding="utf-8-sig",newline="") as stream:
        return {(r["身份"],int(r["Tier"])):r for r in csv.DictReader(stream)}


def field_panel(key):
    data=field_rows()
    if (key,1) not in data:return []
    labels=("伤害","护持","先攻与豁免","其余战斗","情报","交涉","探索","补给","战役")
    lines=["","## 最终综合定档与岗位差额","","两种队伍等权，五种分阶段冒险日占一半。独立岗位含原有测量与出版场景的条件复测。最后一列显示重测单项后，对原始席位净增影响最大的模块。[当前总表](../../tier-adventure-days/field-trial/index.md) · [逐岗位实值](../../tier-adventure-days/field-trial/functional-tiers.csv)","",
           "| 阶段 | 最终档（定档分） | 混合队净增 | 诗人队净增 | 两队等权净增 | 最大模块变化 |","|---|---:|---:|---:|---:|---|"]
    for t in range(1,5):
        r=data[key,t]
        g=max(labels,key=lambda label:abs(float(r[label+"差pp"])))
        lines.append(f"| T{t} | **{r['综合档']}（{float(r['综合定档分']):.3f}）** | {float(r['混合队净增pp']):+.2f} pp | {float(r['诗人队净增pp']):+.2f} pp | {float(r['最终扩展净增pp']):+.2f} pp | {g} {float(r[g+'差pp']):+.2f} pp |")
    return lines


@lru_cache(None)
def supplementary_rows():
    path=Path(__file__).resolve().parent.parent/"overall-score-trial/case-panels.csv"
    if not path.is_file():return {}
    with path.open(encoding="utf-8-sig",newline="") as stream:
        return {(r["身份"],int(r["Tier"])):r for r in csv.DictReader(stream)}


def supplementary_panel(key):
    panels=supplementary_rows()
    if (key,1) not in panels:return []
    cols=("纯护持全程四人","纯护持终场四人","联合日程解封","先攻","指定一人豁免","双重验签","连续签收")
    lines=["","## 补入综合试算的功能题","",
           "以下为本席担任主办者时的达成百分比。纯护持专为四人守闸选招，解封列使用还要完成第六轮目标的联合方案。军令、交涉和战役级接力各有独立的目标与资源预算。[题面与其余条件读数](../../overall-score-trial/protocol.md)","",
           "| Tier | 全程四人留岗 | 终场四人能行动 | 后续解封 | 三人都先动 | 一人过关键豁免 | 两次验签均过 | 连续签收份额 |","|---|---:|---:|---:|---:|---:|---:|---:|"]
    for t in range(1,5):
        r=panels[key,t]
        lines.append(f"| T{t} | "+" | ".join(f"{float(r[c]):.2f}%" for c in cols)+" |")
    return lines+adventure_panel(key)+field_panel(key)
