"""Descriptive evidence and day mix stress tests, kept outside the aggregate score."""

from __future__ import annotations

import json
from contextlib import closing
from math import fsum, isfinite
from .contracts import ENVIRONMENTS
from .storage import read_only
from .reviews.adventure_days import cards_by_tier, half
from .report import table

TITLE = "## 不可替代性与场景敏感性"


def votes_by_stage(bank):
    """Load counts only. Retain measured zero separately from missing evidence."""
    result = {}
    with closing(read_only(bank.path)) as db:
        for sid, t, env, record in db.execute("select subject,tier,environment,evidence from gate"):
            proof = json.loads(record)
            result[sid, t, ENVIRONMENTS[env]] = proof.get("after_votes", proof.get("votes"))
    return result


def witness(votes, levels):
    if votes is None:
        return "缺少同版证据"
    if not votes:
        return "未见单级过线"
    if any(type(n) is not int or not 0 <= n <= levels for n in votes.values()):
        raise ValueError(("Invalid independent witness coverage", levels, votes))
    labels = []
    for name, n in sorted(votes.items(), key=lambda a: (-a[1], a[0])):
        if n:
            labels.append(f"{name} {n}/{levels}" + ("（多数）" if 2 * n > levels else "（局部）"))
    return "、".join(labels) or "未见单级过线"


def sensitivity(tier, days, net_pp, curve):
    """Fix career environment. Reallocate one day's change to the other four evenly."""
    if len(days) != 5 or not all(map(isfinite, days)):
        raise ValueError("Need all five measured day margins")
    base = curve.project(net_pp)[1]

    def change(i, w):
        other = fsum(x for j, x in enumerate(days) if j != i) / 4
        return curve.project(net_pp + (w - 0.10) * (days[i] - other))[1]

    small = [change(i, w) for i in range(5) for w in (0.08, 0.12)]
    dropped = [change(i, 0.0) for i in range(5)]
    diff = [x - base for x in dropped]
    peak = max(map(abs, diff))
    critical = [i for i, x in enumerate(diff) if abs(abs(x) - peak) < 1e-9] if peak >= 1e-9 else []
    return dict(base=base, low=min(small), high=max(small), dropped=dropped, delta=diff, critical=critical)


def details(tier, levels, votes, days, net_pp, curve):
    v = sensitivity(tier, days, net_pp, curve)
    cards = cards_by_tier()[tier]
    d = v["critical"]
    title = "、".join(f"{tier}{cards[i]['id']} {cards[i]['name']}" for i in d) or "五日等效"
    seen = (
        "、".join(f"{v['dropped'][i]:.3f}（{v['delta'][i]:+.3f}）" for i in d) or f"{v['base']:.3f}（不变）"
    )
    return witness(votes, levels), f"{v['low']:.3f}–{v['high']:.3f}", title, seen


def profile_section(rows):
    """Public and private authors pass their own votes and unrounded paired means."""
    records = list(rows)
    if not records or [r["tier"] for r in records] != list(range(1, len(records) + 1)):
        raise ValueError("Non-contiguous stages")
    return "\n".join(
        [
            TITLE,
            "",
            "不可替代性看同条件下比普通替补、固定诗人及异职对照多完成的工作。分母为本阶实测等级数，同一项超过半数记为多数。未过线只说明现有题目未确认该优势。证据独立列出，不加减综合分。",
            "",
            "固定主评环境和其他任务，逐日把 10% 调到 8% 或 12%，余量由另四日均分。下表给出十次试算的分数范围。关键日按撤去后绝对分差最大选取，另四日各占 12.5%。括号内为相对正式分的变化，正数表示撤去后分数上升。这些变化反映场景配比，与两批复算的抽样波动分开。",
            "",
            *table(
                ("阶段", "不可替代性证据", "微调分数范围", "关键冒险日", "撤去后得分（变化）"),
                ((f"T{r['tier']}", *details(**r)) for r in records),
            ),
        ]
    )


def inputs(result, curve, votes, means):
    t = result.tier
    e = result.primary
    k = (result.subject.id, t, e.environment)
    if k not in votes or votes[k] is None:
        raise ValueError(("Missing current independent witnesses", result.subject.key, t))
    return dict(tier=t, levels=result.levels, votes=votes[k], days=means, net_pp=e.net_pp, curve=curve)


def profile(bank, stages, days):
    return profile_section(
        inputs(r, bank.curves[r.tier], days.witnesses, [half(pair) for pair in days.readings(r, r.primary)])
        for r in stages
    )
