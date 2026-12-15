"""Decompose a changed paired gap. This module sees only finished trials."""

from itertools import product

from .decision_trials import table
from .field_profiles import require
from .pareto import paired_band

MENU = (
    "respond/cautious",
    "respond/regular",
    "respond/bold",
    "appointment/cautious",
    "appointment/regular",
    "appointment/bold",
)


def differences(x, y, z, t):
    """Per opening: tested seat and replacement at ordinary and alternate policy."""
    return (z - x, t - y, x - y, z - t, (z - x) - (t - y))


def compare(data, primary):
    result = [
        [
            "enemy",
            "layout",
            "block",
            "alternative",
            "measure",
            "pairs",
            "changeCleric",
            "changeRef",
            "usualGap",
            "alternateGap",
            "gapChange",
            "low025",
            "high975",
            "largerGapWithLowerCleric",
            "smallerGapWithHigherCleric",
        ]
    ]
    for env in product(("spend", "reserve"), ("near", "apart")):
        for block in ("first", "second", "confirmation"):
            panels = ("first", "second") if block == "confirmation" else (block,)
            for policy in MENU:
                if policy == primary:
                    continue
                for metric, scale in (("actual", 0.5), ("ability", 0.5), ("safe", 100)):
                    entries = []
                    for panel in panels:
                        arms = [
                            data[*env, panel, team][p]
                            for p, team in product((primary, policy), ("Cleric", "Ref"))
                        ]
                        require(
                            all(row.keys() == arms[0].keys() for row in arms)
                            and len(arms[0]) == 128,
                            "unmatched replays",
                        )
                        for seed in sorted(arms[0]):
                            entries.append(
                                differences(
                                    *(arm[seed][metric] * scale for arm in arms)
                                )
                            )
                    n = len(entries)
                    means = [sum(col) / n for col in zip(*entries, strict=True)]
                    require(
                        means[0] - means[1] == means[4] == means[3] - means[2],
                        "gap attribution",
                    )
                    result.append(
                        [
                            *env,
                            block,
                            policy,
                            metric,
                            n,
                            *means,
                            *paired_band(tuple(row[4] for row in entries)),
                            sum(row[0] < 0 < row[4] for row in entries),
                            sum(row[4] < 0 < row[0] for row in entries),
                        ]
                    )
    return table(result)


def diagram(fronts):
    points = [
        dict(zip(fronts[0], row, strict=True))
        for row in fronts[1:]
        if row[:3] == ["spend", "near", "confirmation"] and row[5] == "ability"
    ]
    require(
        len(points) == 12 and {x["policy"] for x in points} == set(MENU),
        "incomplete plot",
    )
    colors = {"Cleric": "#00685b", "Ref": "#91460b"}
    body = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 646" width="1120" height="646" role="img" aria-labelledby="title desc">',
        '<title id="title">同样的出发约定，哪支队伍更能兼顾任务和生还？</title>',
        '<desc id="desc">横轴是任务均分，纵轴是全员安全率。圆形为牧师队，方形为替补队。实心表示本队没有其他方案能在一项更好的同时保住另一项。每种方案各用同一组 256 个开场。</desc>',
        '<rect width="1120" height="646" fill="#fafaf7"/>',
        '<g font-family="Noto Sans CJK SC, Microsoft YaHei, sans-serif" fill="#1c333b">',
    ]

    def label(x, y, msg, sz=16, weight=400, align="start", color="#1c333b"):
        body.append(
            f'<text x="{x}" y="{y}" font-size="{sz}" font-weight="{weight}" fill="{color}" text-anchor="{align}">{msg}</text>'
        )

    def line(x0, y0, x1, y1):
        body.append(
            f'<path d="M{x0} {y0}L{x1} {y1}" stroke="#d5dddc" stroke-width="1"/>'
        )

    label(42, 45, "同样的行动约定，两支队伍各能做到什么？", 29, 700)
    label(
        43,
        80,
        "4D  ·  第二席与法师同室  ·  敌人立即使用反应  ·  每种方案 256 个相同开场",
        18,
    )
    label(43, 122, "全员安全率", 16, 600)

    def tx(n):
        return round(98 + (n - 55) * 22, 2)

    def ty(n):
        return round(524 - (n - 75) * 14.6, 2)

    for x in range(55, 86, 5):
        line(tx(x), 144, tx(x), 524)
        label(tx(x), 551, str(x), 16, 400, "middle")
    for y in range(75, 101, 5):
        line(98, ty(y), 784, ty(y))
        label(83, ty(y) + 5, str(y) + "%", 16, 400, "end")
    label(786, 580, "任务均分（满分 100）", 16, 600, "end")

    def symbol(seat, number, x, y, solid):
        c = colors[seat]
        fill = c if solid else "#fafaf7"
        if seat == "Cleric":
            body.append(
                f'<circle cx="{x}" cy="{y}" r="13" stroke="{c}" stroke-width="2" fill="{fill}"/>'
            )
        else:
            body.append(
                f'<rect x="{x-12.5}" y="{y-12.5}" width="25" height="25" rx="3" fill="{fill}" stroke="{c}" stroke-width="2"/>'
            )
        if number:
            label(
                x,
                round(y + 5, 2),
                str(number),
                15,
                700,
                "middle",
                "#ffffff" if solid else c,
            )

    for r in points:
        x, y = r["task"], r["safePct"]
        require(55 <= x <= 86 and 75 <= y <= 100, "plot out of range")
        symbol(r["seat"], MENU.index(r["policy"]) + 1, tx(x), ty(y), r["onFront"])
    line(815, 119, 815, 563)
    for seat, x, title in [("Cleric", 858, "牧师队"), ("Ref", 990, "替补队")]:
        symbol(seat, None, x, 146, True)
        label(x + 22, 152, title, 17, 700, color=colors[seat])
    label(846, 209, "立即开始", 20, 700)
    label(846, 368, "约好等一轮再开始", 20, 700)
    for i in range(6):
        y = 247 + (i % 3) * 34 + (i // 3) * 159
        label(850, y, str(i + 1), 17, 700)
        label(
            883,
            y,
            ("保守", "常规", "进取")[i % 3] + ("    主评" if i == 1 else ""),
            17,
            700 if i == 1 else 400,
        )
    label(846, 518, "实心点在本队的前沿。", 16, 600)
    label(846, 548, "空心点有更好的替代方案。", 16)
    label(
        42,
        616,
        "往右代表任务分更高，往上代表更常全员安全。图中仅比较这两项。实际消耗的法术位另列。",
        17,
    )
    return ("\n".join([*body, "</g>", "</svg>"]) + "\n").encode()
