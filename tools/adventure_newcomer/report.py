"""Turn independent level-13 evidence into a readable, explicitly incomplete review."""

from __future__ import annotations
from collections import Counter
from fractions import Fraction as F
import json, lzma, sys, time
from pathlib import Path
from strength.adventure.validation import digest
from strength.adventure.chain_catalog import require

if __package__:
    from .audit import stats
    from .sheets import BASE, SUB
else:
    from audit import stats
    from sheets import BASE, SUB

NAMES = {"Ref": "普通替补", BASE: "战士本职", SUB: "勇士", "defense": "勇士，另选防御"}
LABELS = {
    "close_sustained": "近距持续",
    "ranged_sustained": "远距持续",
    "close_burst": "近距爆发",
    "ranged_burst": "远距爆发",
    "close_aoe": "近距范围",
    "ranged_aoe": "远距范围",
}


def validate(data):
    group = data["field"]
    require(
        not data["rankEligible"]
        and not data["admission"]["rankEligible"]
        and not group["rankEligible"],
        "diagnostic only",
    )
    require(data["groups"] == 864 and len(data["ruleTrace"]) == 20, "missing inputs")
    start = data["admission"]
    require(
        len(start["schedule"]) == 94
        and len(set(tuple(x[:3]) for x in start["schedule"])) == 94
        and all(
            not a["admitted"] and SUB not in a["members"]
            for a in start["templates"].values()
        )
        and start["publishError"] == "complete both environments before scoring",
        "review new coverage",
    )
    rows = data["physical"]
    require(
        {r["lane"] for r in rows} == set(LABELS)
        and len(rows) == 6
        and all(
            r["identity"] == SUB
            and r["level"] == 13
            and r["edition"] == data["version"]
            and r["profile_count"] == 3
            for r in rows
        ),
        "changed cell",
    )
    require(
        data["status"]["signed"] == 6
        and data["status"]["fixed_cards"] == 18
        and data["status"]["complete"]
        and data["status"]["scope_values_sha256"]
        == "936f49aa0e488117fda1c74c5b3f059bd2f90e86d36d1614e33fa7d4d64b054d"
        and sum(F(r[1]) for r in data["weights"]) == 1,
        "unverified damage",
    )
    from strength.damage.handoff import COLUMNS
    from strength.damage.store import digest as measure

    proofs = [
        (
            (r["identity"], r["shelf"], r["level"], r["lane"]),
            r["proof"],
            *[r[k] for k in COLUMNS],
        )
        for r in sorted(rows, key=lambda q: q["lane"])
    ]
    require(
        measure(proofs) == data["status"]["scope_values_sha256"], "changed raw values"
    )
    first = group["primary"]
    other = group["variant"]
    require(
        len(first) == len(other) == 572
        and [v[0] for v in first] == [v[0] for v in other]
        and digest([v[0] for v in first]) == data["roster"]["roster"],
        "crew or order",
    )
    for (style, reference), timer in zip(data["paired"], group["timers"], strict=True):
        require(
            timer["scheduling"]["variant"] == style
            and len(reference) == len(timer["workers"]) == 4,
            "worker record",
        )
        values = first if style != "defense" else other
        for i, sig in enumerate(reference):
            require(
                sig
                == timer["workers"][i]["seal"]
                == digest([[j, *values[j]] for j in range(i, 572, 4)]),
                "lost or changed attempt",
            )
    return stats({"observed": first, "defense": other})


def text(data):
    checked = validate(data)

    def get(person, task, grid):
        variant = "defense" if person == "defense" else "observed"
        k = SUB if variant == "defense" else person
        a = sum(
            (
                Counter(n)
                for sample, _, role, g, d, n in checked
                if (sample, role, g, d) == (variant, k, grid, task)
            ),
            Counter(),
        )
        require(a["starts"] == 572, "not paired")
        return a

    def panel(grid):
        out = [
            "| 换入同一席位 | 山路脱险人次 | 撤回另待续算 | 已证实交石 | 巨像内取到碎片 | 已证实带回 |",
            "|---|---:|---:|---:|---:|---:|",
        ]
        for k, name in NAMES.items():
            x = get(k, "station", grid)
            y = get(k, "colossus", grid)
            out.append(
                f"| {name} | {x['road']} | {x['earlyExit']} | {x['delivery']} | {y['acquired']} | {y['delivery']} |"
            )
        return "\n".join(out)

    d = {x["lane"]: x["central"] for x in data["physical"]}

    def diff(x, k):
        return get(SUB, x, "square")[k] - get(BASE, x, "square")[k]

    return f"""# 战士 · 勇士（Champion，2024）｜十三级试读

**仅核对两个冒险日的已执行部分与该级伤害。全职业评级、设计评分和名次待核。** 此页用重新建立的角色检验流程，未读取勇士旧评测作为结论。

勇士能更早行动，也更常打出重击。在这次弓手的山路救援里，换掉同样拿长弓的本职战士，确认脱险的民兵多了 {diff("station", "road")} 人次。到税站后，两队确认交出了同样多的传讯石。很多路线已经提前带人撤走，后面的会合、重返与结盟还没有在这套程序里核完。不能据此说救援对结盟没有帮助。

## 这名勇士怎样行动

3 级起，勇士用武器或徒手攻击掷出 19 或 20 就能重击，先攻与力量（运动）检定有优势。打出重击后可以立即移动至多一半速度，这段移动不引发借机攻击。7 级再选一个战斗风格。10 级起，战斗中轮到自己时，若没有英雄激励就可以获得一个。

十三级人物卡穿镶钉皮甲，敏捷 20，生命值 134。采取攻击动作时能攻击三次。长弓攻击加值含弓术为 +12。程序在攻击或豁免的点数不高于 7 时可能使用英雄激励，重掷其中一颗并用新点数。这个门槛是试验策略。原角色数据没把第二个战斗风格落实到保护效果，所以另测事先选择防御、穿甲时 AC 从 17 变成 18。尚未验证运动优势和重击后移动能改变的全部路线。

## 民团救援和《毁灭的巨像》

两题各有两批，每批轮换 286 组三名同伴。每个开局对应同一批搭档、出场顺序和外部条件。山路每场三名民兵，最多 1,716 人次。其余各栏最多 572 场。先按斜走一格 5 尺计算。

{panel("square")}

巨像中，勇士比本职战士多 {diff("colossus", "acquired")} 场取得碎片，多 {diff("colossus", "delivery")} 场确认交付。另选防御后，队员确认脱险从 {get(SUB, "colossus", "square")["safe"]:,} 增至 {get("defense", "colossus", "square")["safe"]:,} 人次，完成交付的场数仍是 {get(SUB, "colossus", "square")["delivery"]}。取到物品、有人脱险和完成委托分别记录。对没能直接证明交付的路线，仍要核对之后能否接走物品。

斜走按 5、10 尺交替的对照如下。两组不要合成双份成绩。

{panel("alternating")}

## 这一等级的伤害记录

从原始输入重新计算该级三个配法的六栏，核对每一份原始数值、份额与来源。表中是按常规配发和实际归属折算的有效削血，占目标起始生命值的百分比（`central`）。伤害的三个配法与上面两道题的固定弓手不同。

| 距离 | 持续（%） | 爆发（%） | 范围（%） |
|---|---:|---:|---:|
| 近 | {d["close_sustained"]:.3f} | {d["close_burst"]:.3f} | {d["close_aoe"]:.3f} |
| 远 | {d["ranged_sustained"]:.3f} | {d["ranged_burst"]:.3f} | {d["ranged_aoe"]:.3f} |

15 级的重击范围继续扩大，18 级取得死亡豁免和浴血恢复方面的能力。十三级的结果没有计入这些能力。更早的山门任务尚未接入勇士与同伴轮换，完整的两种环境、其他等级和其余分项也没有取得同版签收。因此不提供整篇分数或档位。
"""


def report(source, dest):
    raw = json.loads(lzma.decompress(source.read_bytes()))
    output = text(raw)
    dest.write_bytes(output.encode())
    require(dest.read_bytes() == output.encode(), "review not persisted")


if __name__ == "__main__":
    start = time.perf_counter_ns()
    report(*map(Path, sys.argv[1:3]))
    print(time.perf_counter_ns() - start)
