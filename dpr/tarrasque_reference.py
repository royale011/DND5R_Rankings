"""Level-20 single-turn burst reference on the 2025 Tarrasque, beside the tier matrix."""
import argparse
import csv
import gzip
import io
import math
import os
import tempfile
from collections import Counter
from pathlib import Path

from .resource_matrix.model import CASES, CLASSES, CN, OUT
from .resource_matrix.subclasses.catalog import catalog

LANES = ("close_burst", "ranged_burst")
LANE_LABELS = {CN[lane] for lane in LANES}
MAX_HP = 697
SCORE = "查档用未舍入%"
COMMON = ("身份","范围","职业","子职／底盘","等级","正式分项","具名站位（尺）")
RESULT = ("打法","来源","实际射程或触及（尺）","开始条件","消耗环阶","截断前期望HP",
          "有效削血HP","占697HP的未舍入%","满血一回合击杀率","动作与资源")


def subjects():
    for key, label in CASES.items():
        yield key, ("底盘" if key in CLASSES else "构筑对照"), CLASSES.get(key,label), label, key, None
    for spec in catalog():
        cls = "EldritchKnight" if spec.name=="Eldritch Knight" else spec.cls
        yield spec.key, ("EGW对照" if spec.source=="EGW" else "官方子职"), CLASSES[spec.cls], spec.display, cls, spec


def current_levels(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return {(r["身份"],r["分项"]):r for r in csv.DictReader(file)
                if r["等级"]=="20" and r["分项"] in LANE_LABELS}


def candidate_values(row):
    raw, effective, kill = (float(x) for x in (row.raw,row.effective,row.kill))
    if not all(math.isfinite(x) for x in (raw,effective,kill)):
        raise ValueError(("non-finite named damage",row.name))
    if not 0<=kill<=1 or not -1e-8<=effective<=min(MAX_HP,raw)+1e-7 or kill*MAX_HP>effective+1e-6:
        raise ValueError(("impossible capped damage",row.name,raw,effective,kill))
    return (row.name,row.source,row.reach,row.start,row.slot,repr(raw),repr(effective),
            repr(100*effective/MAX_HP),repr(kill),row.note)


def render(summary, totals):
    lines = ["# 泰拉斯奎的 20 级单体爆发对照", "",
             "2025《怪物图鉴》的泰拉斯奎为 CR 30、AC 25、697 HP。下表把每个 20 级角色放在离它 5 尺或 60 尺的位置，比较自己这个回合用已核准打法能打掉多少实际 HP。怪物满血并保有六次传奇抗性。比较常规武器、可合法选取的专长和当日自身资源。每条路线基于战前已选定的一套配置。角色在自己的回合只可使用这套配置已有的能力。", "",
             "反弹甲壳使魔法飞弹及要求远程攻击检定的法术对它无效。火焰和毒素免疫，钝击、穿刺和挥砍通常各减半。无视相应抗性或改变伤害类型时，逐次按实际效果结算。进入贴身距离后仍可使用能合法命中该位置的法术。远距对照保持 60 尺。两种站位都假设角色已经获得这一个可行动回合。跨阶段的正式百分比另用各自的参考血池和资源权重。[2025 泰拉斯奎源文](../../../../DND5e_chm/怪物图鉴2025/多类型/泰坦/泰拉斯奎.htm) · [完整参照数据](tarrasque-20.csv) · [已核准的各条打法](tarrasque-20-routes.csv.gz)", "",
             "比较时使用已核准路线中有效 HP 最高者，同值优先取击杀率较高者。表中最高值给出这套打法可以兑现的结果。新增法术、物品、打法组合或付费部署可以另测更新。一次攻击、持续两场和一整个 Tier 的综合表现有各自的窗口。若一次刻意配置的攻击已对满血目标通过 EX 核验，可按该次证人复用。[具名 EX](deployment-ex.csv) · [近战 CME、武士与奥法拟像的单独条件](../../2026-11-28-dpr-tarrasque-melee.md)", "",
             "| 20 级底盘或构筑 | 5 尺有效 HP | 5 尺占满血 | 60 尺有效 HP | 60 尺占满血 |",
             "|---|---:|---:|---:|---:|"]
    lookup = {(r["身份"],r["正式分项"]):r for r in summary}
    for key, label in CASES.items():
        near,far = (lookup[key,CN[lane]] for lane in LANES)
        cells=[label]
        for r in (near,far):
            cells.extend((f"{float(r['有效削血HP']):.2f}",f"{float(r['占697HP的未舍入%']):.2f}%"))
        lines.append("| "+" | ".join(cells)+" |")
    discipline=next((r for r in summary if "/Discipline Domain/" in r["身份"] and r["具名站位（尺）"]==60),None)
    if discipline and "圣光箭" in discipline["打法"]:
        lines += ["","## 法术攻击检定与反弹甲壳","",
                  f"戒律领域的圣光箭由引导神力提供。虽然它要求远程法术攻击检定，发动的是职业特性，反弹甲壳对此没有效力。20 级在 60 尺用神圣干预施展圣居，给适用目标光耀易伤，再以附赠动作发射圣光箭。这套配置的当轮有效削血为 {float(discipline['有效削血HP']):.2f} HP，占目标满血 {float(discipline['占697HP的未舍入%']):.2f}%。相同站位直接施展需要远程攻击检定的灼热射线或魔能爆，会被甲壳拦下。圣居无需专注，后续撼世神行不会终止它，目标仍须处于所选区域内。[职业特性与发动条件](../../../../5etools-src/data/class/class-cleric.json) · [逐条法术、职业动作与实际伤害](tarrasque-20-routes.csv.gz)"]
    lines += ["",f"全表有 {len(summary)} 个身份×站位对照，保留 {sum(totals.values()):,} 条有来源的候选记录。完整 CSV 可按职业、子职和距离筛选。常态的全资源加权数值与这个满血特定对照分别列示。[各职业的评测论据](review-evidence/README.md)",""]
    return "\n".join(lines)


def audit(out=OUT):
    folder=Path(out)/"official"
    levels=current_levels(folder/"levels.csv")
    expected={(key,CN[lane]) for key,*_ in subjects() for lane in LANES}
    if set(levels)!=expected:
        raise ValueError("本次 20 级参照与正式逐级身份不一致")
    best, visits = {}, Counter()
    with gzip.open(folder/"tarrasque-20-routes.csv.gz","rt",encoding="utf-8-sig",newline="") as stream:
        for row in csv.DictReader(stream):
            key=row["身份"],row["正式分项"]
            raw, eff, prob = (float(row[n]) for n in ("截断前期望HP","有效削血HP","满血一回合击杀率"))
            if (key not in expected or row["等级"]!="20" or int(row["具名站位（尺）"])!=(5 if key[1]=="近距爆发" else 60)
                    or not all(map(math.isfinite,(raw,eff,prob))) or not 0<=prob<=1
                    or not 0<=eff<=min(raw,MAX_HP)+1e-7 or prob*MAX_HP>eff+1e-6
                    or float(row["占697HP的未舍入%"])!=100*eff/MAX_HP):
                raise ValueError(("无效的具名伤害证据",key,row["打法"]))
            visits[key]+=1
            value=(eff,prob,raw)
            if key not in best or value>best[key][0]:
                best[key]=value,tuple(row[c] for c in RESULT)
    with (folder/"tarrasque-20.csv").open(encoding="utf-8-sig",newline="") as stream:
        seen=set()
        for row in csv.DictReader(stream):
            key=row["身份"],row["正式分项"]
            if (key in seen or key not in best or int(row["已核不同打法数"])!=visits[key]
                    or tuple(row[c] for c in RESULT)!=best[key][1]
                    or row["同级高难参照加权%"]!=levels[key][SCORE]):
                raise ValueError(("具名参照与实测候选或正式目标不一致",key))
            seen.add(key)
    if seen!=expected or set(best)!=expected:
        raise ValueError(("具名参照缺少身份或距离",expected-seen))
    return len(seen),sum(visits.values())


def generate(out=OUT):
    from .tarrasque_spells import spell_candidates
    from .tarrasque_weapons import weapon_candidates
    folder = Path(out)/"official"
    levels = current_levels(folder/"levels.csv")
    summary, counts, seen = [], Counter(), set()
    fields=(*COMMON,"同级高难参照加权%","已核不同打法数",*RESULT)
    with tempfile.TemporaryDirectory(dir=folder) as temporary:
        stage = Path(temporary)
        with (stage/"tarrasque-20-routes.csv.gz").open("wb") as binary:
            with gzip.GzipFile(filename="",mode="wb",fileobj=binary,mtime=0) as compressed:
                with io.TextIOWrapper(compressed,encoding="utf-8",newline="") as stream:
                    route_writer=csv.writer(stream,lineterminator="\n")
                    route_writer.writerow((*COMMON,"候选类别",*RESULT))
                    for key,scope,cls_name,label,cls,spec in subjects():
                        for lane in LANES:
                            identity=(key,CN[lane])
                            if identity not in levels or identity in seen:
                                raise ValueError(("major corpus/named reference mismatch",identity))
                            seen.add(identity)
                            meta=(key,scope,cls_name,label,20,CN[lane],5 if lane=="close_burst" else 60)
                            unique={}
                            for kind, candidates in (("本体武器／徒手",weapon_candidates(cls,spec,lane)),
                                                     ("本体施法",spell_candidates(cls,spec,lane))):
                                for proof in candidates:
                                    values=candidate_values(proof)
                                    if values in unique:continue
                                    unique[values]=proof
                                    route_writer.writerow((*meta,kind,*values))
                                    counts[kind]+=1
                            if not unique:raise ValueError(("no verified fallback",identity))
                            best=max(unique.values(),key=lambda r:(r.effective,r.kill,r.raw))
                            summary.append(dict(zip(fields,(*meta,levels[identity][SCORE],len(unique),*candidate_values(best)))))
        if seen!=set(levels):
            raise ValueError(("incomplete named target reference",set(levels)-seen))
        with (stage/"tarrasque-20.csv").open("w",encoding="utf-8-sig",newline="") as stream:
            writer=csv.DictWriter(stream,fields,lineterminator="\n")
            writer.writeheader()
            writer.writerows(summary)
        (stage/"tarrasque-20.md").write_text(render(summary,counts),encoding="utf-8",newline="\n")
        for f in stage.iterdir():os.replace(f,folder/f.name)
    return len(summary),sum(counts.values())


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out",type=Path,default=OUT)
    cli.add_argument("--audit",action="store_true",help="按已发布的具名条件重查全部对照")
    args=cli.parse_args()
    if not args.audit:generate(args.out)
    print("已核实的泰拉斯奎对照与候选数",audit(args.out))
