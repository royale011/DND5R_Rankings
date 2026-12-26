"""Keep campaign history, a tested route and a complete day distinct."""

import json
import subprocess
from pathlib import Path

from strength.storage import ROOT

from . import current_bank, fungi_edition
from .chain_catalog import require
from .sortie_results import rows
from .validation import verify_bundle

ROOTS = ROOT / "docs/work-notes"
SCOPES = ROOTS / "relief-20261219/scope.csv"
CARD = {
    "1A": "从护送队伍启程起记车马与人员，带着伏击的损失进洞。",
    "1B": "追溯到出发和潮汐。洞口至次晨已另核，等待不自动恢复。",
    "1C": "核对闭馆前取得的消息、门票与工具，保留开馆和警报时钟。",
    "1D": "查夜袭前的值守、位置和休息，警报打断后逐人确认恢复。",
    "1E": "从上山整备与侦察开始，返村再来要保留守军变化和绳索去向。",
    "2A": "先记抵城和防守准备，分别跟踪来袭、居民与遗物。",
    "2B": "从入镇前最后有证据的休整起，追踪装置启动、调查和通行。",
    "2C": "保留先前取得的证言和记忆变化，不能在终场恢复失去的线索。",
    "2D": "查明到镇与起火时刻。救援、侦察、夺宝及返航共享时间和消耗。",
    "2E": "从首次进入区域起追踪巡逻、开门和警报，分区不刷新敌我资源。",
    "3A": "从抵达前哨和可知的情报出发，保留撤回、警戒和定位线索。",
    "3B": "保留地区灾变的进展与转移成本，先核实抵达前最近的安全停留。",
    "3C": "按两支盟军的行程逐段交接人手、计划和双方已知的消息。",
    "3D": "先核查进入裂口的手段与支付，再开门、护持、撤回和关门。",
    "3E": "追溯至接近仪式区时的资源，仪式倒计时另按触发计算。",
    "4A": "保留前室真实时间、伤亡、资源和行动顺序，另核主动耽搁。",
    "4B": "带入外交筹码与既有承诺，跨日要复核人质状态和双方履约。",
    "4C": "逐批跟踪前置调度、通路和军团位置，不能从最后一批独立开局。",
    "4D": "核验第22层的营地、通行物、法印与答案，再继承至两室。当前仅试验17级。",
    "4E": "保留已取得的碎片、抵达成本和剩余时间，不从终场反推全日。",
}

CHECKS = {
    "codex": "从同意寻书起算，搜索、避险和带人离开共用同一时钟。",
    "hollow": "回看找到 Serapio 之前的调查和伤势。确认抵达时他是否仍能同行。",
    "rhyme": "隔离起点和查找诅咒的支出都延续到最后一次尝试。",
    "salvage": "从登船记录携行和工具，带入取箱、运送和撤离阶段。",
    "spa": "身份查证耗时和当时还有谁能接应，都带入营救。",
    "axe": "保留进学院前的查访结果和工具，确认能否带出并交还乐器。",
    "gold": "继承取证方式、证言和主管核实所需的时间。",
    "miners": "从进入矿洞开始记录照明、支撑与救治，三名矿工逐人核对。",
    "memories": "沿用穿越记忆之路的消耗，按实际获知的内容交涉。",
    "shard": "记录寻找修复手段的耗时，实际结算修复后的震动。",
    "express": "从登车时的准备出发，保留移动、接触守卫和传送限制。",
    "pangil": "从查访开始，追踪救援、查明原因与交锋时的剩余人手。",
    "festival": "按实际立场和会面顺序保留承诺与消耗，不能合并敌对路线。",
    "nightsea": "出发前查明水下呼吸、移动和返程手段各自的时限。",
    "pages": "沿用接到消息、追踪和取回书页的同一条行动记录。",
    "colossus": "从接近巨像起追踪移动和救治。拿到碎片才启动自毁。",
    "mark": "核对印记的进展、调查和赶路时间，按真实休整恢复。",
    "scroll": "从护送之前清点物品，沿途保护、探查和使用卷轴分别记账。",
    "spire": "继承到达撤离点时的人员状态、清场成本和飞艇时刻。",
}


def inventory():
    """One review requirement per scheduled occurrence, including alternate AUD opening."""
    original = {v["card"]: v for v in rows(SCOPES)}
    new = {v["key"]: v for v in current_bank.candidates() if v["use"] == "模拟题量"}
    result = []
    for tier in range(1, 5):
        p = current_bank.plan(tier)
        for s in p.cases:
            k = s.key
            if k in CARD:
                title = original[k]["name"]
                todo = CARD[k]
            elif k == "pyarados":
                title = original["AUD4"]["name"]
                todo = "按民团救援或香炉任务起点开局，保留山路伤亡、任务物与税站交付。两个起点共用一个位置。"
            else:
                title = new[k]["goal"]
                todo = CHECKS.get(k, new[k]["carry"])
            scope = (
                "conditional"
                if k == "4D" and s.level == 17
                else "handoff"
                if k == "1B" and s.level == 2
                else "review"
            )
            result.append(
                {
                    "tier": tier,
                    "level": s.level,
                    "key": k,
                    "book": s.book,
                    "title": title,
                    "status": s.status,
                    "evidence": scope,
                    "review": todo,
                }
            )
    require(
        len(result) == len({(v["level"], v["key"]) for v in result}) == 53
        and {v["key"] for v in result} == CARD.keys() | new.keys()
        and all(v["review"] for v in result),
        "day coverage",
    )
    return result


def capture(out):
    require(not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()), "external edition")
    base = fungi_edition.build(str(out))
    verify_bundle(base, base.name)
    require(
        base.name == json.loads(Path(__file__).with_name("daystart_sources.json").read_bytes())["dosi"],
        "different initial party",
    )
    script = Path(__file__).with_name("daystart_cave.mjs")
    with (out / "paired.jsonl").open("xb") as f:
        subprocess.run(
            ["node", "--v8-pool-size=1", str(script), str(base), json.dumps(list(range(1, 65)))],
            stdout=f,
            check=True,
            timeout=480,
        )
    verify_bundle(base, base.name)


def evidence(path):
    samples = [json.loads(line) for line in path.read_bytes().splitlines()]
    require(len(samples) == 64, "missing native openings")
    out = []
    for seed, (a, b) in enumerate(samples, 1):
        start = (a["segments"] or [a])[0]["states"]
        require(
            a["seed"] == b["seed"] == seed
            and a["longRest"] == "available"
            and b["longRest"] == "unavailable"
            and not b["segments"]
            and not b["recovered"]
            and a["open"] == b["open"]
            and start["start"] == b["states"]["start"]
            and start["afterFight"] == b["states"]["afterFight"],
            "changed prior combat",
        )
        party = set()
        for k, x in enumerate(a["segments"]):
            require(
                x["id"] not in party
                and x["at"] - x["begin"] >= 28800
                and x["receipt"]
                and x["states"]["handoff"]["at"] == x["at"],
                "rest without period",
            )
            following = (a["segments"][k + 1 :] or [a])[0]["states"]["start"]
            require(following == {"at": x["at"], "state": x["after"]}, "reset at night")
            party.add(x["id"])
        require(a["recovered"] == [[x["id"], x["at"]] for x in a["segments"]], "dawn before rest")

        def measure(v):
            state = v["states"]["handoff"]["state"]
            return sum(x[0] for x in state), sum(x[2] for x in state if len(x) > 2)

        if b["gift"]:
            require(
                b["gift"] == 64800
                and b["open"] < 64800
                and b["states"]["afterFight"]["state"] == b["states"]["handoff"]["state"],
                "free refill at dawn",
            )
        hp, slots = measure(a)
        h, s = measure(b)
        out.append(
            {
                "seed": seed,
                "open": b["open"],
                "rests": len(party),
                "gift": a["gift"],
                "waitGift": b["gift"],
                "delivered": a["delivered"],
                "waitDelivered": b["delivered"],
                "hp": hp,
                "waitHp": h,
                "first": slots,
                "waitFirst": s,
            }
        )
    return out


if __name__ == "__main__":
    import sys

    capture(Path(sys.argv[1]))
