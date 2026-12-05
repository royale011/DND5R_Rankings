"""Fold fresh public C/D observations into an independent, frozen-band validation.

Measure with strength.holdout. This reader neither chooses new lines nor changes any published score.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import math
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations, pairwise
from pathlib import Path
from statistics import median

from tools.ranking_scale import V1_CUTS

from .batch_review import Review, counts, references
from .contracts import LEVELS
from .function.core import FIELD_W, packed, sampled_seat_batches, tier
from .holdout import (
    DECISIONS,
    EDITION,
    INPUT,
    PAIR,
    PROTOCOL,
    SEEDS,
    design,
    digest,
    old_error,
    plan,
    result_path,
    roster,
    validate,
)
from .percentiles import REFERENCE_FILE, REFERENCE_ID, official_position
from .reproduction.observations import read
from .scale import Calibration
from .score_tables import csv_bytes
from .storage import PUBLIC, ROOT, atomic_bytes, checksum, write_json

OUT = PAIR / "holdout-v1"
ARCHIVE = "absolute.json.gz"
TABLE = "四批复核.csv"
CURVES = ROOT / "docs/work-notes/tier-adventure-days/field-trial/conversion.csv"
REFERENCE = "official-subclasses-equal-class-2026-12-05-linear-v3"


# Never apply later policy decisions to the observations used to evaluate v1.
EX = (48.5, 58.5, 61.0, 67.5)
V1_ORDER = ("D+", "C-", "C", "C+", "B", "B+", "A", "A+", "S", "S+")


def archived_band(t, score, p=None):
    from bisect import bisect_right

    if score >= EX[t - 1]:
        return "EX"
    if p is None:
        p = official_position(t, score)
    return "D" if p == 0 else V1_ORDER[bisect_right(V1_CUTS[t - 1], p)]


def archived_review(t, pair, refs):
    fixed = tuple(archived_band(t, x) for x in pair)
    positions = tuple(ref.percentile(x) for ref, x in zip(refs[t], pair, strict=True))
    relative = tuple(archived_band(t, x, p) for x, p in zip(pair, positions, strict=True))
    return Review(t, tuple(pair), fixed, positions, relative)


def contributions(x, ordinary, bard, team):
    """Daily margins followed by free-seat / occupied-seat field contrasts, two ordered batches."""
    if (len(x), len(ordinary), len(bard)) != (88, 88, 68):
        raise ValueError("Incomplete daily or field results")
    day = [math.fsum(10 * (x[i] - ordinary[i]) for i in range(2 * team + b, 20, 4)) for b in (0, 1)]
    field = [0.0, 0.0]
    for j in range(34):
        i = 20 + 2 * j
        pair = sampled_seat_batches(x[i : i + 2], ordinary[i : i + 2], bard[2 * j : 2 * j + 2], team)
        for b in (0, 1):
            field[b] += pair[b] * FIELD_W[j // 2] / 2
    return [day, field]


def unit(recipe, lv, absolute):
    terms = [(coefficient, absolute(co, k, lv, area)) for co, k, area, coefficient in recipe]
    return [
        [[math.fsum(w * x[j][g][b] for w, x in terms) for b in range(2)] for g in range(2)]
        for j in range(2)
    ]


def official_inputs():
    data = roster()
    return {(k, t): arr for k, t, env, arr in read(PAIR / "batches.json.gz")["rows"] if (k, t) in data}


def curves():
    with CURVES.open(encoding="utf-8-sig") as f:
        return {
            int(x["Tier"]): Calibration(*(float(x[col]) for col in ("净增中心pp", "档序中心", "每pp斜率")))
            for x in csv.DictReader(f)
        }


def combine(work):
    """Gather disjoint shards without selecting a result by its C/D outcome."""
    specs = [plan(d) for d in work]
    if not specs or any(x != specs[0] for x in specs):
        raise ValueError("Different or missing plans")
    spec = specs[0]
    records = []
    for job in sorted(spec["jobs"], key=lambda j: (j[2], *j)):
        choices = [result_path(d, job) for d in work if result_path(d, job).is_file()]
        if len(choices) != 1:
            raise ValueError(("Expected one signed job", job, len(choices)))
        body = read(choices[0])
        validate(body, job, spec["id"])
        records.append(body)
    return dict(spec=spec, records=records)


def project(bundle):
    """Verify every archived A/B task and its mixture, then score C/D with frozen inputs."""
    spec = bundle["spec"]
    levels, units = design()
    if (
        spec["jobs"] != [list(x) for x in units]
        or spec["edition"] != EDITION
        or spec["protocol"] != PROTOCOL
    ):
        raise ValueError("Wrong holdout roster")
    hashes = (
        checksum(INPUT / "observations.json"),
        checksum(PAIR / "batches.json.gz"),
        checksum(DECISIONS),
    )
    if (
        (spec["observations"], spec["baseline"], spec["decisions"]) != hashes
        or spec["id"] != digest([PROTOCOL, EDITION, *hashes, SEEDS, units])
        or spec["seeds"] != json.loads(packed(SEEDS))
    ):
        raise ValueError("Unexpected observations, input decisions or seeds")
    if (spec["levels"], spec["stages"]) != (len(levels), len(roster())):
        raise ValueError("Incorrect coverage")
    actors = {}
    peers = {}
    events = 0
    max_error = 0.0
    for task, record in zip(sorted(units, key=lambda j: (j[2], *j)), bundle["records"], strict=True):
        validate(record, task, spec["id"])
        co, k, lv, z, shared = task
        data = record["observations"]
        err = old_error(task, data)
        if err > 1e-8 or err != record["gap"]:
            raise ValueError(("Independent historical check failed", task, err))
        max_error = max(max_error, err)
        events += sum(len(v[0]) for v in data.values())
        if shared:
            peers[co, lv, z] = data
        else:
            actors[co, k, lv, z] = data["candidate"]

    @lru_cache(512)
    def margins(co, k, lv, z):
        seats = peers[co, lv, z]
        return [
            [
                [line[b] for b in (0, 1)]
                for line in contributions(
                    actors[co, k, lv, z][run], seats["reference"][run], seats["bard"][run], j
                )
            ]
            for run in (0, 1)
            for j in (0, 1)
        ]

    source = official_inputs()
    entries = roster()
    coeffs = curves()
    baseline_gap = 0.0
    projected_gap = 0.0
    stage_values = {}
    scratch = defaultdict(list)
    for (k, lv), recipe in levels.items():
        t = tier(lv)
        pair = [unit(recipe, lv, lambda *a, run=run: margins(*a)[run * 2 : run * 2 + 2]) for run in (0, 1)]
        original = source[k, t][lv - LEVELS[t - 1][0]]
        baseline_gap = max(
            baseline_gap,
            max(abs(pair[0][j][g][i] - original[j][g][i]) for j in (0, 1) for g in (0, 1) for i in (0, 1)),
        )
        scratch[k, t].append(pair)
    if baseline_gap > 1e-8:
        raise ValueError(("Old paired contributions differ", baseline_gap))
    with (PUBLIC / "score-tables" / EDITION / "全部阶段与环境.csv").open(encoding="utf-8-sig") as f:
        net = {
            (r["身份"], int(r["Tier"])): float(r["两队净增pp"])
            for r in csv.DictReader(f)
            if r["类型"] == "subclass" and r["书目"] == "same" and r["主副版本"] == "采用"
        }
    if net.keys() != entries.keys():
        raise ValueError("Unmatched net points")
    for name, r in entries.items():
        k, t = name
        arr = scratch[name]
        n = int(r["实测等级数"])
        if len(arr) != n:
            raise ValueError(("Incomplete stage", k, t))
        fixed = float(r["固定伤害贡献pp"]) + float(r["固定受控题贡献pp"])
        computed = []
        for run in (0, 1):
            for i in (0, 1):
                x, y = [
                    math.fsum(row[run][j][g][i] for row in arr for j in (0, 1)) / (2 * n) for g in (0, 1)
                ]
                computed.append([coeffs[t].project(fixed + x + y)[1], x, y])
        orig = [float(r[f"{c} 批重算分"]) for c in "AB"]
        projected_gap = max(projected_gap, max(abs(computed[i][0] - orig[i]) for i in (0, 1)))
        # Exact published precision for A/B avoids reversing identities that are physically tied.
        stage_values[name] = dict(
            row=r,
            net=net[name],
            score=float(r["未舍入综合分"]),
            ab=tuple(orig),
            cd=tuple(v[0] for v in computed[2:]),
            terms=computed[2:],
        )
    if projected_gap > 1e-8:
        raise ValueError(("Historical score differs", projected_gap))
    proof = dict(
        physical_jobs=len(units),
        actors=len(actors),
        paired_controls=len(peers),
        levels=len(levels),
        stages=len(entries),
        per_pair_values=events,
        ab_max_abs_error=max_error,
        ab_group_max_abs_error_pp=baseline_gap,
        ab_score_max_abs_error=projected_gap,
    )
    return stage_values, proof


def flip(x, y):
    return (x[0] - y[0]) * (x[1] - y[1]) < 0


def dispersion(values):
    v = sorted(values)
    return dict(
        median=median(v),
        p90=v[math.ceil(0.9 * len(v)) - 1],
        p95=v[math.ceil(0.95 * len(v)) - 1],
        maximum=v[-1],
    )


def grade_before(t, x):
    from bisect import bisect_right

    if x >= EX[t - 1]:
        return "EX"
    return ["D", "C", "B", "B+", "A-", "A", "A+", "S-", "S", "S+"][
        bisect_right((20, 40, 50, 60, 200 / 3, 220 / 3, 80, 260 / 3, 280 / 3), official_position(t, x))
    ]


def grade_original_c(t, x):
    from bisect import bisect_right

    cuts = [20, 40, 50, 60, 200 / 3, 220 / 3, 80, 260 / 3, 280 / 3]
    for i, v in {1: {0: 21.5, 2: 51.5, 6: 79.5}, 2: {1: 39, 4: 67.5, 7: 88}, 3: {5: 72.5}, 4: {}}[
        t
    ].items():
        cuts[i] = v
    if x >= EX[t - 1]:
        return "EX"
    return ["D", "C", "B", "B+", "A-", "A", "A+", "S-", "S", "S+"][
        bisect_right(cuts, official_position(t, x))
    ]


def diagnostics(stages):
    if REFERENCE_ID != REFERENCE:
        raise ValueError("This check requires the frozen linear-v3 reference")
    pairs = {m: {k: z[m] for k, z in stages.items()} for m in ("ab", "cd")}
    scales = {m: references(p) for m, p in pairs.items()}
    rows = []
    summary = {}
    baseline_summary = read(PAIR / "summary.json")
    for t in range(1, 5):
        # Sort on the exact signed primary score and net, without consulting C or D.
        items = sorted(
            [z for (k, j), z in stages.items() if t == j],
            key=lambda z: (-z["score"], -z["net"], z["row"]["身份"]),
        )
        n = len(items)

        def changed(fn, p, t=t):
            return fn(t, p[0]) != fn(t, p[1])

        for s in items:
            s["batch"] = {m: archived_review(t, s[m], scales[m]) for m in pairs}
            if s["batch"]["ab"].category != s["row"]["两批复核"] or s["row"]["综合档位"] != archived_band(
                t, s["score"]
            ):
                raise ValueError(("A/B category mismatch", s["row"]["身份"], t))
        meta = dict(n=n, adjacent=n - 1)
        for m in ("ab", "cd"):
            inverted = [(i, j) for i, j in combinations(range(n), 2) if flip(items[i][m], items[j][m])]
            meta[m] = dict(
                fixed=sum(changed(archived_band, z[m]) for z in items),
                fixed_transitions=dict(
                    sorted(
                        Counter(
                            "/".join(sorted(z["batch"][m].fixed)) for z in items if changed(archived_band, z[m])
                        ).items()
                    )
                ),
                previous=sum(changed(grade_before, z[m]) for z in items),
                original_c=sum(changed(grade_original_c, z[m]) for z in items),
                relative=sum(z["batch"][m].relative[0] != z["batch"][m].relative[1] for z in items),
                categories=counts(z["batch"][m] for z in items),
                adjacent_flips=sum(flip(x[m], y[m]) for x, y in pairwise(items)),
                adjacent_across=sum(
                    flip(x[m], y[m]) and x["row"]["综合档位"] != y["row"]["综合档位"]
                    for x, y in pairwise(items)
                ),
                all_flips=len(inverted),
                across_bands=sum(
                    items[i]["row"]["综合档位"] != items[j]["row"]["综合档位"] for i, j in inverted
                ),
                width=dispersion(abs(z[m][0] - z[m][1]) for z in items),
            )
        old = baseline_summary["by_tier"][str(t)]
        if any(
            meta["ab"][k] != old[key]
            for k, key in (
                ("fixed", "batch_band_changes"),
                ("adjacent_flips", "reversed_pairs"),
                ("all_flips", "all_reversals"),
                ("across_bands", "across_bands"),
            )
        ):
            raise ValueError("A/B summary did not reproduce")
        diff = []
        switches = Counter()
        for s in items:
            k = s["row"]["身份"]
            score = s["score"]
            ab, cd = s["ab"], s["cd"]
            # Under the linear scale the published A/B point is the mean unless an endpoint clips.
            if not math.isclose(math.fsum(ab) / 2, score, abs_tol=1e-8, rel_tol=0) or not all(
                0 < x < 70 for x in (*ab, *cd)
            ):
                raise ValueError(("Clipped score needs a separate mean calculation", k, t))
            check = math.fsum(cd) / 2
            gap = check - score
            diff.append(gap)
            hit = changed(archived_band, ab)
            later = changed(archived_band, cd)
            switches[
                ("两次都跨" if hit else "仅新批跨") if later else ("仅旧批跨" if hit else "两次都未跨")
            ] += 1
            observation = (*ab, *cd)
            rows.append(
                [
                    t,
                    k,
                    s["row"]["中文名"],
                    s["row"]["采用环境"],
                    s["row"]["实测等级数"],
                    s["row"]["综合档位"],
                    repr(score),
                    *map(repr, observation),
                    repr(check),
                    repr(gap),
                    archived_band(t, check),
                    *[archived_band(t, x) for x in observation],
                    *[s["batch"][m].category for m in ("ab", "cd")],
                    *[repr(x) for m in ("ab", "cd") for x in s["batch"][m].positions],
                    *[g for m in ("ab", "cd") for g in s["batch"][m].relative],
                    repr(min(observation)),
                    repr(max(observation)),
                    repr(max(observation) - min(observation)),
                    *[repr(x) for _, day, field in s["terms"] for x in (day, field)],
                ]
            )
        means = [(z["score"], math.fsum(z["cd"]) / 2) for z in items]
        meta.update(
            joint=dict(switches),
            mean_shift=math.fsum(diff) / n,
            mean_abs_gap=dispersion(abs(x) for x in diff),
            rms_gap=math.sqrt(math.fsum(x * x for x in diff) / n),
            mean_flips=sum(flip(a, b) for a, b in pairwise(means)),
            mean_grade_changes=sum(changed(archived_band, p) for p in means),
            mean_grade_changes_previous=sum(changed(grade_before, p) for p in means),
            full_width=dispersion(max((*s["ab"], *s["cd"])) - min((*s["ab"], *s["cd"])) for s in items),
        )
        summary[str(t)] = meta
    header = [
        "Tier",
        "身份",
        "中文名",
        "正式采用环境",
        "实测等级数",
        "正式主档",
        "正式未舍入分",
        "A 分",
        "B 分",
        "C 分",
        "D 分",
        "CD 均分",
        "CD 均分减正式分",
        "CD 均分固定档",
        *[f"{k} 固定档" for k in "ABCD"],
        "AB 分类",
        "CD 分类",
        *[f"{k} 同批 P" for k in "ABCD"],
        *[f"{k} 同批档" for k in "ABCD"],
        "四批最低",
        "四批最高",
        "四批极差",
        "C 冒险日贡献pp",
        "C 岗位贡献pp",
        "D 冒险日贡献pp",
        "D 岗位贡献pp",
    ]
    if any(len(r) != len(header) for r in rows):
        raise ValueError("Unexpected diagnostic columns")
    return summary, csv_bytes(header, rows)


def summary_md(report):
    by = report["tiers"]
    proof = report["validation"]

    def total(*path):
        def get(d):
            for k in path:
                d = d[k]
            return d

        return sum(get(x) for x in by.values())

    lines = [
        "# 四阶子职的独立复核",
        "",
        f"固定数值版 `{EDITION}` 的正式环境、档线、两队与任务配比。共 {proof['stages']:,} 个同书子职阶段，覆盖 {proof['levels']:,} 个实际出版等级。C、D 使用独立于 A、B 和预选流程的新确认种子。只重新测量冒险日和现场岗位，保留原有伤害与受控题。此复核不改动正式成绩。",
        "",
        f"两批固定档位不同的阶段，原 A/B 有 **{total('ab', 'fixed')}** 项，独立 C/D 有 **{total('cd', 'fixed')}** 项。把新两批取均值与原正式分比较，有 **{total('mean_grade_changes')}** 项换档。前两项比较单批结果，最后一项比较两组均值。",
        "",
        f"[逐项分数、档位和同批位置]({TABLE}) · [统计明细](summary.json) · [复核输入]({ARCHIVE}) · [运行方法](../../../../../strength/README.md#独立批次复核)",
        "",
        "## 固定档线下的复现情况",
        "",
        "| 阶段 | 子职数 | A/B 跨档 | C/D 跨档 | 两次都跨 | 仅 C/D 跨 | 均分换档 | 四批极差中位数 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for t, v in by.items():
        lines.append(
            f"| T{t} | {v['n']} | {v['ab']['fixed']} | {v['cd']['fixed']} | {v['joint'].get('两次都跨', 0)} | {v['joint'].get('仅新批跨', 0)} | {v['mean_grade_changes']} | {v['full_width']['median']:.3f} |"
        )
    lines += [
        "",
        "## 新样本下的分界选择",
        "",
        "三套门槛全部在看 C/D 结果之前确定。使用同一份线性分、冻结官方 P 和 EX 分数线。旧线指十二档以前的十个常规档，原版丙只移动七条门槛，现行方案采用十二档。改变档数本身就会影响跨档次数，不能只靠最少跨档选出最合适的方案。",
        "",
        "| 阶段 | 旧线 A/B | 旧线 C/D | 原版丙 A/B | 原版丙 C/D | 十二档 A/B | 十二档 C/D |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for t, v in by.items():
        lines.append(
            f"| T{t} | "
            + " | ".join(str(v[m][s]) for s in ("previous", "original_c", "fixed") for m in ("ab", "cd"))
            + " |"
        )
    lines += [
        "| 合计 | "
        + " | ".join(str(total(m, s)) for s in ("previous", "original_c", "fixed") for m in ("ab", "cd"))
        + " |",
        "",
        "## 哪些主档之间换得最多",
        "",
        "按固定分界对同一身份的两次读数计数。下面只列各阶前三种档位组合，不区分升降，一次跳过多个门槛也只计一项。完整组合见统计明细。",
        "",
        "| 阶段 | A/B 最常见的变化 | C/D 最常见的变化 |",
        "|---|---|---|",
    ]

    def top(p):
        counts = sorted(p["fixed_transitions"].items(), key=lambda v: (-v[1], v[0]))
        return "、".join(f"{k}（{n}）" for k, n in counts[:3])

    for t, v in by.items():
        lines.append(f"| T{t} | {top(v['ab'])} | {top(v['cd'])} |")
    lines += [
        "",
        "## 名次与分差",
        "",
        "固定正式 A/B 榜的相邻配对再看新样本。A/B 本身参与排序和选线，这会影响新旧批次的可比性。严格领先者互换才算反转，同分不计。均分差取 C/D 均分减去原正式分，保留正负号描述共同移动。绝对差的分位数按身份统计。",
        "",
        "| 阶段 | 相邻对 | A/B 反转 | C/D 反转 | 两组均分反转 | 平均分差 | 绝对差中位数 | 绝对差 P90 | 绝对差 P95 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for t, v in by.items():
        gap = v["mean_abs_gap"]
        lines.append(
            f"| T{t} | {v['adjacent']} | {v['ab']['adjacent_flips']} | {v['cd']['adjacent_flips']} | {v['mean_flips']} | {v['mean_shift']:+.4f} | {gap['median']:.4f} | {gap['p90']:.4f} | {gap['p95']:.4f} |"
        )
    lines += [
        "",
        "四批极差是观测到的最高分减最低分。P95 表示本阶约 95% 的子职两组均分绝对差没有超过这个数，不代表某个角色的 95% 置信区间。各身份共用部分场景、底盘和替补。岗位会用配对中的另一批选人，同一对内也有依赖。四批不足以给每个身份建立精确的统计误差带。",
        "",
        "## 反转集中在同一主档里吗",
        "",
        "主档一律取原正式榜。每格前一个数是交换先后的配对数，后一个数是其中原本分属不同主档的配对数。相邻只看榜上挨着的两人，全部配对则让每个同阶子职和其余子职各比一次，去掉重复。",
        "",
        "| 阶段 | 全部配对数 | 相邻 A/B 反转／跨档 | 相邻 C/D 反转／跨档 | 全部 A/B 反转／跨档 | 全部 C/D 反转／跨档 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for t, v in by.items():
        lines.append(
            f"| T{t} | {math.comb(v['n'], 2):,} | "
            + " | ".join(
                f"{v[m][a]:,} / {v[m][b]:,}"
                for a, b in (("adjacent_flips", "adjacent_across"), ("all_flips", "across_bands"))
                for m in ("ab", "cd")
            )
            + " |"
        )
    lines += [
        "",
        "## 同批相对位置",
        "",
        "每批用当批的官方参照查 P。下表统计同一个子职在两批中的相对档位是否一致。固定档与同批档可以同时变化，两个计数不能直接相加。",
        "",
        "| 阶段 | A/B 同批跨档 | C/D 同批跨档 | A/B 双重临界 | C/D 双重临界 |",
        "|---|---:|---:|---:|---:|",
    ]
    for t, v in by.items():
        lines.append(
            f"| T{t} | {v['ab']['relative']} | {v['cd']['relative']} "
            f"| {v['ab']['categories'].get('双重临界', 0)} | {v['cd']['categories'].get('双重临界', 0)} |"
        )
    lines += [
        "",
        "## 复算范围",
        "",
        f"{proof['physical_jobs']:,} 个任务包含 {proof['actors']:,} 个候选或校准任务及 {proof['paired_controls']} 个共用对照。按同一角色、书架、等级、地区、队伍、策略与资源重放 A/B，检查 {proof['per_pair_values']:,} 个原始读数，最大绝对偏差 {proof['ab_max_abs_error']:.3g}。两队逐级日程和岗位净增的最大偏差为 {proof['ab_group_max_abs_error_pp']:.3g} 个百分点，阶段分最大绝对偏差 {proof['ab_score_max_abs_error']:.3g} 分。",
        "",
        "固定档使用原版正式参照。同批档使用本批同一份 143 个官方子职的加权分布，13 个职业等权，职内均分，最高分及以上为 P100。非官方子职只查询该 P。额外路线、私设、本职及具名构筑不参加本次子职统计。保留所有四批的方向，未用新批结果筛选样本或更新分界。",
    ]
    return ("\n".join(lines) + "\n").encode()


def produce(bundle):
    values, proof = project(bundle)
    tables, body = diagnostics(values)
    report = dict(
        edition=EDITION,
        reference=REFERENCE,
        protocol=PROTOCOL,
        plan=bundle["spec"]["id"],
        seeds=SEEDS,
        validation=proof,
        tiers=tables,
        source_hashes={
            "reference": checksum(REFERENCE_FILE),
            "original": checksum(PAIR / "两批复算.csv"),
            "conversion": checksum(CURVES),
            "decisions": checksum(DECISIONS),
        },
    )
    return report, body


def publish(dest, work, *, check):
    path = dest / ARCHIVE
    if check:
        bundle = read(path)
    else:
        bundle = combine(work)
    report, detail = produce(bundle)
    if not check:
        new = gzip.compress(packed(bundle).encode(), compresslevel=6, mtime=0)
        if path.exists() and read(path) != bundle:
            raise ValueError("Refusing to replace different holdout evidence")
        if not path.exists():
            atomic_bytes(path, new)
    report["source_hashes"]["archive"] = checksum(path)
    report["source_hashes"]["table"] = hashlib.sha256(detail).hexdigest()
    page = summary_md(report)
    if check:
        if (
            read(dest / "summary.json") != json.loads(packed(report))
            or detail != (dest / TABLE).read_bytes()
            or page != (dest / "README.md").read_bytes()
        ):
            raise ValueError("Stale holdout report")
    else:
        atomic_bytes(dest / TABLE, detail)
        atomic_bytes(dest / "README.md", page)
        write_json(dest / "summary.json", report)

    return report["validation"]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    p.add_argument("--output", type=Path, default=OUT)
    p.add_argument("work", nargs="*", type=Path)
    args = p.parse_args()
    if args.check == bool(args.work):
        p.error("choose --check or one or more completed work directories")
    print(publish(args.output, args.work, check=args.check))


if __name__ == "__main__":
    main()
