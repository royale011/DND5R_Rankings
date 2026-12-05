"""Signed decomposition of net dispersion, using only adopted same-book public subclasses."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
from dataclasses import dataclass
from itertools import combinations

from .contracts import GROUP_WEIGHTS
from .storage import PUBLIC, checksum

GROUPS = tuple(GROUP_WEIGHTS)
TITLES = ("冒险日", "个人伤害", "现场岗位", "受控题")
COLUMNS = ("冒险日贡献pp", "伤害贡献pp", "岗位贡献pp", "受控题贡献pp")
SOURCE = "全部阶段与环境.csv"
SHEET = "权重影响力.csv"
GUIDE = "权重影响力.md"
EPS = 1e-10


@dataclass(frozen=True)
class Sample:
    key: str
    total: float
    parts: tuple[float, ...]


def samples(raw):
    result = {t: [] for t in range(1, 5)}
    for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        if (r["类型"], r["书目"], r["主副版本"]) != ("subclass", "same", "采用"):
            continue
        result[int(r["Tier"])].append(
            Sample(r["身份"], float(r["两队净增pp"]), tuple(float(r[c]) for c in COLUMNS))
        )
    return result


def analyze(rows):
    """A covariance share may be negative. With zero variance the share is undefined."""
    n = len(rows)
    if n < 2 or len({r.key for r in rows}) != n:
        raise ValueError("Need at least two distinct identities without duplicates")
    for r in rows:
        if (
            len(r.parts) != len(GROUPS)
            or not all(map(math.isfinite, (r.total, *r.parts)))
            or abs(math.fsum(r.parts) - r.total) > EPS
        ):
            raise ValueError(("Inconsistent group contributions", r.key))
    y = [r.total for r in rows]

    def center(values):
        mean = math.fsum(values) / n
        return mean, [x - mean for x in values]

    _, dy = center(y)
    ss = math.fsum(v * v for v in dy)
    records = []
    for i, group in enumerate(GROUPS):
        mean, dx = center([r.parts[i] for r in rows])
        share = math.fsum(u * v for u, v in zip(dx, dy, strict=True)) / ss if ss else None
        no = [math.fsum(r.parts[:i] + r.parts[i + 1 :]) for r in rows]
        flipped = new_ties = old_ties = 0
        for j, k in combinations(range(n), 2):
            before = y[j] - y[k]
            after = no[j] - no[k]
            if abs(before) <= EPS:
                old_ties += 1
            elif abs(after) <= EPS:
                new_ties += 1
            elif before * after < 0:
                flipped += 1
        records.append(
            dict(
                group=group,
                weight=GROUP_WEIGHTS[group],
                mean=mean,
                sd=math.sqrt(math.fsum(x * x for x in dx) / n),
                share=share,
                pairs=math.comb(n, 2),
                flips=flipped,
                old_ties=old_ties,
                new_ties=new_ties,
            )
        )
    if ss and not math.isclose(math.fsum(r["share"] for r in records), 1, abs_tol=1e-9, rel_tol=0):
        raise ValueError("Contributions do not decompose the total variance")
    return records


def outputs(raw, edition):
    from .score_tables import csv_bytes

    data = samples(raw)
    rows = []
    table = []
    for t, group in data.items():
        result = analyze(group)
        n = len(group)
        shares = []
        for name, r in zip(TITLES, result, strict=True):
            frac = r["share"]
            shares.append("无离散" if frac is None else f"{frac:.2%}")
            rows.append(
                [
                    f"T{t}",
                    n,
                    name,
                    format(r["weight"], ".12g"),
                    f"{r['mean']:.10f}",
                    f"{r['sd']:.10f}",
                    "" if frac is None else f"{frac:.12f}",
                    r["pairs"],
                    r["old_ties"],
                    r["new_ties"],
                    r["flips"],
                ]
            )
        table.append((t, n, shares, [r["flips"] for r in result]))
    lines = [
        "# 四组任务分别拉开了多少差距",
        "",
        f"数值版 `{edition}`。每个阶段只看实际出版到该阶的公开同书子职，每个身份等权，沿用各自正式采用的生涯环境。本职、额外书架、具名构筑和私设均不计入。",
        "",
        "## 净增差异的构成",
        "",
        "默认权重规定每类任务在总评中占多少。下表各阶的百分比描述这一组实际解释了多少子职间的净增差异，同一角色的贡献占比另算。",
        "",
        "| 阶段 | 子职数 | 冒险日 | 个人伤害 | 现场岗位 | 受控题 |",
        "|---|---:|---:|---:|---:|---:|",
        "| 默认权重 | — | " + " | ".join(f"{GROUP_WEIGHTS[k]:.0%}" for k in GROUPS) + " |",
    ]
    lines += [f"| T{t} | {n} | " + " | ".join(shares) + " |" for t, n, shares, _ in table]
    lines += [
        "",
        "设 Y 为各子职的两队席位净增，X 为其中某组已乘权重的贡献。表中使用 Cov(X, Y) / Var(Y)。四组相加为 100%（显示时有舍入）。某组在其他组偏低的人物身上贡献更大时，可能抵消一部分差异，产生负值。总净增完全相同时没有可分解的差异。组间相关性已包含在内，不能据此推断独立因果作用，也不据此重设权重。",
        "",
        "## 去掉一组会改变多少对的先后",
        "",
        "每次只去掉指定一组，不换行动、装备、队伍或生涯环境。其余三组保持相对比例，统一乘正数不影响先后，直接比较剩余净增。两次都严格分出高低且先后相反才计数，差距不超过 1×10⁻¹⁰ 个百分点时按同分处理。此处比较所有无序配对，与 A/B 抽样反转不同。",
        "",
        "| 阶段 | 全部配对 | 去掉冒险日 | 去掉个人伤害 | 去掉现场岗位 | 去掉受控题 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    lines += [
        f"| T{t} | {math.comb(n, 2):,} | " + " | ".join(f"{x:,}" for x in flips) + " |"
        for t, n, _, flips in table
    ]
    lines += [
        "",
        f"[均值、总体标准差、各组份额与同分对数]({SHEET}) · [未舍入的双环境明细]({SOURCE})",
        "",
        f"输入 SHA-256 `{hashlib.sha256(raw).hexdigest()}`。CSV 中权重与方差份额用小数表示，均值与总体标准差的单位是百分点。平分及换序计数基于净增，无须把显示分反算回去。",
    ]
    return {
        GUIDE: ("\n".join(lines) + "\n").encode(),
        SHEET: csv_bytes(
            (
                "Tier",
                "子职数",
                "任务组",
                "默认权重",
                "加权贡献均值pp",
                "加权贡献总体标准差pp",
                "净增方差份额",
                "全部配对",
                "原同分对",
                "新增同分对",
                "去掉本组后严格换序对",
            ),
            rows,
        ),
    }


def check(folder, edition):
    meta = json.loads((folder / "scores-manifest.json").read_bytes())
    if checksum(folder / SOURCE) != meta["files"][SOURCE]:
        raise ValueError("Changed detail input")
    raw = (folder / SOURCE).read_bytes()
    for name, body in outputs(raw, edition).items():
        if checksum(folder / name) != meta["files"][name] or (folder / name).read_bytes() != body:
            raise ValueError(("Stale influence report", name))
    counts = {f"T{t}": len(group) for t, group in samples(raw).items()}
    if counts != meta["tier_subclasses"]:
        raise ValueError("Wrong cohort")
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", required=True)
    args = parser.parse_args()
    edition = json.loads((PUBLIC / "current.json").read_bytes())["release"]
    print(check(PUBLIC / "score-tables" / edition, edition))
