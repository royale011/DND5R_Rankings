"""Run from the repository root: python -m dpr.resource_matrix."""
import argparse
import csv
import hashlib
import io
import json
import os
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from statistics import mean
from .engine import SEED, solve_class_level
from .model import CASES,CLASSES,CN,LANES,OUT,TIER_LEVELS
from .attribution import ACTOR_COLUMNS, credited_actors
from .scoring import BAND_STATUS, DPR_SCALE_VERSION, VIEWS, grade

SOURCE_KEYS=("gains","base","scarce","rich","own_only","all20","all60","se_bound")
SCENARIOS={"N":"常规","own":"自身追加","build":"自选补项","item":"单件物品","ally":"一名队友","A":"追加可组合",
           "X0":"极限单人冷启动","Xs":"极限单人含条件","Xt":"极限含支援","sacrifice":"含自毁代价"}


def decimal(x):
    return f"{x:.6f}"


def write_csv(path,columns,rows):
    with path.open("w",encoding="utf-8-sig",newline="") as fp:
        wr=csv.writer(fp,lineterminator="\n")
        wr.writerow(columns)
        from .display import localized
        wr.writerows([localized(v) for v in row] for row in rows)


def publish(results,out):
    out.mkdir(parents=True,exist_ok=True)
    levelrows=[];scenario_rows=[];tierrows=[];rank_scores={};choice_rows=[]
    dist=Counter()
    for cls,cn in CASES.items():
        for t,(lo,hi) in enumerate(TIER_LEVELS,1):
            for lane in LANES:
                levels=[results[lv,cls][lane] for lv in range(lo,hi+1)]
                agg=lambda key:mean(v[key] for v in levels)
                avg=lambda n,k:mean(v[n][k] for v in levels)
                score=agg("base");rank=grade(lane,score,t);dist[rank]+=1
                status=BAND_STATUS[lane.rsplit("_", 1)[-1]]
                vals=[]
                for n in VIEWS:
                    vals.extend((decimal(avg(n,"raw")),decimal(avg(n,"damage")),decimal(avg(n,"pct")),decimal(avg(n,"attributed"))))
                gains=[mean(v["gains"][i] for v in levels) for i in range(6)]
                tierrows.append([cn,t,CN[lane],*vals,decimal(score),rank,*map(decimal,gains),
                                 *[decimal(agg(k)) for k in ("scarce","rich","own_only","all20","all60","se_bound","nativeUsed","ungated","potential","no_build","double_build","personal")], DPR_SCALE_VERSION, status, repr(score),
                                  *(repr(mean(v)) for v in zip(*(credited_actors(r) for r in levels)))])
                rank_scores[cn,t,lane]=score
                for lv,v in zip(range(lo,hi+1),levels):
                    target=v["target"]
                    levelrows.append([cn,t,lv,CN[lane],target["cr"],target["count"],target["hp"],target["ac"],
                        json.dumps(target["saves"],separators=(",",":")),target["sample"],v["routes"],v["finalists"],
                        *[decimal(v[k]) for k in ("base","scarce","rich","own_only","all20","all60","se_bound","nativeUsed","ungated","potential","no_build","double_build","personal")],
                        grade(lane,v["base"],t),*[decimal(a) for a in v["gains"]],
                        *[decimal(v[n]["pct"]) for n in ("N20","N60","A20","Xt20")], DPR_SCALE_VERSION, status, repr(v["base"]),*map(repr,credited_actors(v))])
                    for name,damage,used,mixed,kind in v["optional_routes"]:
                        opp,route=v["alternatives"][str((0,kind=="单击"))]
                        choice_rows.append([cn,t,lv,CN[lane],name,kind,decimal(damage),decimal(opp),route,decimal(used),decimal(mixed)])
                    for n in VIEWS:
                        s=v[n]
                        scenario_rows.append([cn,t,lv,CN[lane],n,SCENARIOS[n],*map(decimal,(s["raw"],s["damage"],s["pct"],
                            s["attributed"],s["at20"],s["flat60"],s["kill20"]*100,s["se20"])),s["route"],s["reach"],s["fallback"],s["ledger"]])
    gain_headers=["自身追加增量pp","专门构筑增量pp","单件装备增量pp","单名队友增量pp","极限装备及条件增量pp","第二名队友增量pp"]
    write_csv(out/"action-cost.csv",["职业","Tier","等级","分项","可选手段","占用动作","全覆盖有效伤害","同目标机会成本","参照动作","部署加权伤害_20尺或近距","部署加权伤害_距离混合"],choice_rows)
    write_csv(out/"level-scenarios.csv",["职业","Tier","等级","分项","情形代码","情形","原始期望每轮","有效削血每轮","有效占比%",
             "此情形可归因有效%","20尺或近距占比%","同配置60尺或近距占比%","20尺或近距全灭概率%","有效伤害标准误_20尺或近距",
             "选中路线","可兑现距离尺","远距后备","动作与资源"],scenario_rows)
    write_csv(out/"levels.csv",["职业","Tier","等级","分项","CR","目标数","单只HP","AC","豁免","CR样本数","候选数","复算数",
        "加权%","资源稀少%","资源丰富%","无外部%","全部20尺或近距%","全部60尺或近距%","抽样误差参照pp","常规可部署%","去掉动作门槛%","含公共物品纸面期望%","补项构筑0%","补项构筑30%","含通用出身的个人可部署%","等级rank",
        *gain_headers,"常规20尺或近距%","常规60尺独立择优%","追加20尺或近距%","极限20尺或近距%","DPR量尺版本","档线状态","查档用未舍入%",*ACTOR_COLUMNS],levelrows)
    three=[SCENARIOS[n]+s for n in VIEWS for s in ("原始DPR","有效DPR","有效%","可归因有效%")]
    write_csv(out/"tiers.csv",["职业","Tier","分项",*three,"最终加权%","rank",*gain_headers,
                              "资源稀少%","资源丰富%","无外部%","全部20尺或近距%","全部60尺或近距%","抽样误差参照pp","常规可部署%","去掉动作门槛%","含公共物品纸面期望%","补项构筑0%","补项构筑30%","含通用出身的个人可部署%","DPR量尺版本","档线状态","查档用未舍入%",*ACTOR_COLUMNS],tierrows)
    write_rank_table(out,rank_scores)
    print(f"{len(tierrows)} tier grades, {len(levelrows)} levels/aspects, {len(scenario_rows)} named projections; {dict(dist)}")


def write_rank_table(out,scores,verified_ex=(),conditional=None):
    conditional=conditional or {}
    lines=["# 13 个无子职底盘与两个对照案例的六项 DPR 加权评级","",
           f"本表使用 `{DPR_SCALE_VERSION}`。六项均用未舍入加权削血百分比查档。若本期及以后仍有已测官方子职能达到沿用的 S+，整套档线继续适用。各期下限与数值依据见[官方全样本上界](official/ceilings.md)。[正式评审口径、阶段档线与 EX 判据](../../../.codex/skills/official-dnd-ranking-review/references/dpr-scale.md)","",
           "字母由已核算的未舍入有效削血百分比查得。逐级与阶段 CSV 保存完整精度，本表百分比显示至两位小数。近距单体持续与远程单体持续使用中等难度目标，爆发使用高难目标，范围按整组初始血量结算。各配置的采用概率、逐级新增路线和资源条件见[本轮校准](../2026-11-28-official-subclass-dpr.md)。","",
           "[阶段数值与资源贡献](tiers.csv) · [逐级情形和胜出打法](level-scenarios.csv) · [逐级权重与目标](levels.csv) · [具名条件 EX](official/deployment-ex.csv)",""]
    for t,(lo,hi) in enumerate(TIER_LEVELS,1):
        lines += [f"## T{t}（{lo}–{hi} 级）","","| 职业 | "+" | ".join(CN[l] for l in LANES)+" |",
                  "|---|"+"---:|"*len(LANES)]
        for cls,cn in CASES.items():
            cells=[]
            for lane in LANES:
                value=scores[cn,t,lane]
                rank="EX" if (cn,t,lane) in verified_ex else grade(lane,value,t)
                tag=" · 条件EX" if (cls,t,CN[lane]) in conditional and rank!="EX" else ""
                cells.append(f"{rank} · {value:.2f}%{tag}")
            lines.append("| "+(cn if cls in CLASSES else "**"+cn+"（对照）**")+" | "+" | ".join(cells)+" |")
        lines.append("")
    (out/"ranks.md").write_text("\n".join(lines),encoding="utf-8",newline="\n")



def regrade(out):
    """Republish letter grades from durable full-precision measurements."""
    lane_names = {label: lane for lane, label in CN.items()}
    level_scores = {}
    tier_scores = {}
    from .subclasses.deployment_ex import published_certificates
    ledger=out/"official/deployment-ex.csv"
    level_proofs,stage_proofs,certified=published_certificates(ledger)
    by_name={cn:cls for cls,cn in CASES.items()}
    tier_ex = set()
    reports = {}
    source_bytes = {}
    for filename, rank_column, display in (("levels.csv", "等级rank", "加权%"),
                                           ("tiers.csv", "rank", "最终加权%")):
        source_bytes[filename] = (out / filename).read_bytes()
        with io.StringIO(source_bytes[filename].decode("utf-8-sig"), newline="") as fp:
            reader = csv.DictReader(fp)
            columns = reader.fieldnames or []
            if "查档用未舍入%" not in columns:
                raise ValueError(f"{filename} 缺少查档用未舍入%，请使用保留完整精度的测算结果")
            rows = list(reader)
            if "条件EX见证" not in columns:columns.append("条件EX见证")
        for row in rows:
            tier = int(row["Tier"])
            lane = lane_names[row["分项"]]
            value = float(row["查档用未舍入%"])
            if decimal(value) != row[display]:
                raise ValueError(f"{filename} 的显示百分比与未舍入测算不一致")
            ordinary = grade(lane, value, tier)
            scope_id=by_name.get(row["职业"],row["职业"])
            if ledger.exists() or row[rank_column]!="EX":
                row[rank_column]="EX" if filename=="tiers.csv" and (scope_id,tier,lane) in certified else ordinary
            axis=int(row["等级"]) if filename=="levels.csv" else tier
            proofs=level_proofs if filename=="levels.csv" else stage_proofs
            row["条件EX见证"]=proofs.get((scope_id,axis,row["分项"]),"")
            if filename=="tiers.csv" and row[rank_column]=="EX":
                tier_ex.add((row["职业"], tier, lane))
            row["DPR量尺版本"] = DPR_SCALE_VERSION
            row["档线状态"] = BAND_STATUS[lane.rsplit("_", 1)[-1]]
            if filename == "levels.csv":
                level = int(row["等级"])
                if not 1 <= tier <= len(TIER_LEVELS) or not TIER_LEVELS[tier-1][0] <= level <= TIER_LEVELS[tier-1][1]:
                    raise ValueError(f"{filename} 中 {level} 级与 T{tier} 不符")
                key = (row["职业"], level, lane)
                scores = level_scores
            else:
                key = (row["职业"], tier, lane)
                scores = tier_scores
            if key in scores:
                raise ValueError(f"{filename} 重复测算格 {key}")
            scores[key] = value
        reports[filename] = (columns, rows)

    expected_levels = {(name, lv, lane) for name in CASES.values()
                       for lo, hi in TIER_LEVELS for lv in range(lo, hi+1) for lane in LANES}
    expected_tiers = {(name, t, lane) for name in CASES.values()
                      for t in range(1, len(TIER_LEVELS)+1) for lane in LANES}
    if level_scores.keys() != expected_levels or tier_scores.keys() != expected_tiers:
        raise ValueError("逐级表或阶段表与测算对象、等级和六项分项不符")
    for (name, tier, lane), value in tier_scores.items():
        lo, hi = TIER_LEVELS[tier-1]
        average = mean(level_scores[name, lv, lane] for lv in range(lo, hi+1))
        if value != average:
            raise ValueError(f"{name} T{tier} {lane} 的阶段百分比与逐级均值不符")

    # Validate the complete pair above, then replace only changed grade reports.
    with tempfile.TemporaryDirectory(dir=out) as directory:
        stage = Path(directory)
        for filename, (columns, rows) in reports.items():
            with (stage / filename).open("w", encoding="utf-8-sig", newline="") as fp:
                writer = csv.DictWriter(fp, fieldnames=columns, lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)
        write_rank_table(stage, tier_scores, tier_ex, stage_proofs)
        if any((out / name).read_bytes() != original for name, original in source_bytes.items()):
            raise ValueError("测算表在查档过程中发生变化，请从当前数值重新查档")
        for filename in (*reports, "ranks.md"):
            dest = out / filename
            generated = stage / filename
            if not dest.exists() or dest.read_bytes() != generated.read_bytes():
                generated.replace(dest)
    print(f"按已有未舍入百分比重查 {len(level_scores)} 个逐级分项和 {len(tier_scores)} 个阶段分项。")


def main():
    """The class matrix and official subclass matrix share a publishing entry point."""
    from .subclasses.__main__ import main as official_matrix
    official_matrix()


if __name__=="__main__":main()
