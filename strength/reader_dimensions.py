"""Reader-facing groups over the unchanged signed measurement coordinates."""
from __future__ import annotations

from functools import cache
from math import fsum, isclose

TITLES = ("冒险日", "战斗能力", "非战斗能力")
KEYS = ("adventure", "combat", "noncombat")
DEFAULTS = (.5, .3, .2)
AXIS_TITLES = (
    "自身生存", "保护与救助队友", "控制战场", "魔法反制与解除",
    "团队增益", "机动与投送", "侦察与情报", "社交与交涉",
    "环境探索", "制造与补给", "战略能力",
)
DAMAGE_TITLES = (
    "近距离持续攻击单个目标", "远距离持续攻击单个目标",
    "近距离爆发攻击单个目标", "远距离爆发攻击单个目标",
    "近距离攻击多个目标", "远距离攻击多个目标",
)
FIELD_TITLES = (
    "承受攻击并继续任务", "及时救醒伤员", "护送并完成两次交接",
    "帮助三名队友抢先行动", "帮助三名队友通过豁免", "帮助指定队友通过豁免",
    AXIS_TITLES[0], AXIS_TITLES[2], AXIS_TITLES[3], AXIS_TITLES[4],
    AXIS_TITLES[5], AXIS_TITLES[1], *AXIS_TITLES[6:],
)
CONTROL_TITLES = (*AXIS_TITLES, "守住关口五轮", "帮助三名队友抢先行动",
                  "帮助三名队友通过豁免", "帮助指定队友通过豁免",
                  "仿写签名并通过盘问", "限时赶到各站并签收")
DESCRIPTIONS = (
    "连续完成多场任务，观察战斗、探索、交涉和资源安排合起来的表现。",
    "伤害、自保、保护队友、控场和战斗中的移动。",
    "情报、交涉、探索、补给，以及影响整段冒险的战略能力。",
)
SECTION_HELP = {
    "自身生存": "减少伤害、抵抗控制，并在受到威胁时继续行动或维持专注。",
    "保护与救助队友": "替队友挡住危险、救醒倒地者、治疗伤势或解除妨碍行动的状态。",
    "控制战场": "限制敌人的移动和行动、分隔战场，或打断敌人正在做的事。",
    "魔法反制与解除": "阻止施法、解除已经生效的法术，或迫使对方失去专注。",
    "团队增益": "提高队友攻击、检定、豁免和先攻的表现，或为队友提供额外行动机会。",
    "机动与投送": "抢占位置、越过障碍，以及把自己或队友送到需要的位置。",
    "侦察与情报": "发现威胁、调查线索，或取得远处、过去事件和关键人物的信息。",
    "社交与交涉": "说服、威吓、协商或交流，促成合作并取得需要的信息与许可。",
    "环境探索": "通过潜行、开锁、寻路和处理环境障碍，帮助队伍抵达目标。",
    "制造与补给": "取得食物和水、制作或修补物品，并为接下来的任务做准备。",
    "战略能力": "影响整段冒险进程的手段，如传讯调援、远距离或跨位面转移、复活和突破关键封锁；仍须满足对应等级、资源和使用条件。",
    "伤害输出（DPR）": "比较近、远距离的单体持续、单体爆发和范围伤害。评分使用原有目标、资源与时间窗口。",
    "战斗场景": "在指定威胁、距离和时间限制下，检查能否继续任务、救人、护送或帮助队友。",
    "限时办事": "检查能否完成文书核验，或在规定时间内赶到各站并签收。",
}


def dimension(term: str) -> int:
    prefix, _, rest = term.partition(".")
    if prefix == "day":
        return 0
    if prefix in {"damage", "ward", "alarm"}:
        return 1
    if prefix == "field":
        index = int(rest.partition(".")[0])
        if 0 <= index < 17:
            return 1 if index < 12 else 2
    if prefix == "control":
        index = int(rest.partition(".")[0])
        if 0 <= index < 11:
            return 1 if index < 6 else 2
    if prefix == "civil":
        return 2
    raise ValueError(("Unknown reader dimension", term))


def regroup(values: dict[str, float]) -> tuple[float, ...]:
    parts = [[], [], []]
    for term, value in values.items():
        parts[dimension(term)].append(value)
    result = tuple(map(fsum, parts))
    if not isclose(fsum(result), fsum(values.values()), abs_tol=1e-9, rel_tol=0):
        raise ValueError("Reader groups changed total contribution")
    return result


def contribution(bank, result, policy):
    return regroup(bank.task_contributions(result.subject.key, result.tier, result.primary.environment, policy))


def label(text: str) -> str:
    from .function.core import AXES, FIELDS
    if text in AXES:
        return AXIS_TITLES[AXES.index(text)]
    if text in FIELDS:
        return FIELD_TITLES[FIELDS.index(text)]
    return {"抄签与口令": CONTROL_TITLES[15], "连续签收": CONTROL_TITLES[16],
            "五轮守闸": CONTROL_TITLES[11]}.get(text, text)


@cache
def sections():
    """One partition of the 45 existing UI subitems, with method kept as a tag."""
    rows = [[("连续冒险", tuple((0, i) for i in range(5)))],
            [("伤害输出（DPR）", tuple((1, i) for i in range(6)))], []]
    field_axes = (6, 11, 7, 8, 9, 10, 12, 13, 14, 15, 16)
    for axis, title in enumerate(AXIS_TITLES):
        rows[1 if axis < 6 else 2].append((title, ((3, axis), (2, field_axes[axis]))))
    rows[1].append(("战斗场景", tuple((2, i) for i in range(6)) + tuple((3, i) for i in range(11, 15))))
    rows[2].append(("限时办事", ((3, 15), (3, 16))))
    expected = {(g, i) for g, n in enumerate((5, 6, 17, 17)) for i in range(n)}
    actual = [pair for group in rows for _, pairs in group for pair in pairs]
    if len(actual) != len(expected) or set(actual) != expected:
        raise ValueError("Reader categories must partition all subitems exactly once")
    return tuple(tuple(group) for group in rows)


def metadata(items, group_weights):
    """Build names and ratios without altering a single absolute source weight."""
    result = []
    for tier in items:
        groups = []
        for d, subgroups in enumerate(sections()):
            names, methods, slots, blocks, weights = [], [], [], [], []
            for title, coordinates in subgroups:
                indices = []
                for g, i in coordinates:
                    indices.append(len(names))
                    name = (tier[g]["names"][i] if g == 0 else DAMAGE_TITLES[i] if g == 1
                            else FIELD_TITLES[i] if g == 2 else CONTROL_TITLES[i])
                    method = "完整冒险日" if g == 0 else "伤害测试" if g == 1 else "场景测试" if g == 2 else "单项测试" if i < 11 else "专项场景"
                    names.append(name)
                    methods.append(method)
                    slots.append([g, i])
                    weights.append(group_weights[g] * tier[g]["defaults"][i])
                blocks.append({"title": title, "indices": indices, "description": SECTION_HELP.get(title, "同一类能力分别保留单项测试和场景测试的原有比重。")})
            mass = fsum(weights)
            if not isclose(mass, DEFAULTS[d], abs_tol=1e-12, rel_tol=0):
                raise ValueError(("Reader group mass changed", TITLES[d], mass))
            groups.append(dict(names=names, methods=methods, slots=slots, sections=blocks,
                               defaults=[w / mass for w in weights]))
        result.append(groups)
    return dict(version="reader-dimensions-v1", titles=TITLES, keys=KEYS, defaults=DEFAULTS,
                descriptions=DESCRIPTIONS, items=result)
