"""Which result needs an escort? Map task contracts separately from actual replay coverage."""

import json
from collections import Counter, defaultdict

from . import secure_history as earlier
from .chain_catalog import read, require
from .validation import digest

CARDS = earlier.DATA / "tier-adventure-days/cards.json"
CONDITIONS = {
    "1A": ("向导的处境、洪水和敌情", "分人护车或进洞", "核对活向导返村和两车各自通过"),
    "1B": (
        "已打碎晶体、同伴倒地和火蛇位置",
        "改派能接近并拖离的人，保留原先掩护",
        "按在场收礼和真实返程分别结算",
    ),
    "1C": ("闭馆时间、报警和出口", "持卵者受阻后交接", "接应人收卵与全员免于被扣押分开"),
    "1D": ("村民位置、敌人靠近和封路", "分批引路，保留殿后者的去路", "两批抵达与守军知情分开"),
    "1E": ("入口、警报与失联时间", "守住来路或重新接人", "核实谁进了山门守备区及最后一人出界"),
    "2A": (
        "两处街口的危险和遗物去向",
        "救伤员、护送和追夺要分派不同的人或错开",
        "分别验证街口、人员脱险、遗物和报告",
    ),
    "2B": ("失控的装置、已暴露的居民", "分人停机与引路", "永久停机不追认先前伤亡"),
    "2C": ("谁记得见证和备份存放处", "交接证据，单查见证人是否能抵达", "按证据交回和纠正被接受验收"),
    "2D": (
        "火场伤者、约定信号、失约及目击敌情",
        "核对折返后的法术位、同行同意和接替送件",
        "救人、两枚宝石装回、原队生还和海盗威胁分别记录",
    ),
    "2E": ("钥印、通路与警报", "持钥者失能后查实际接手", "两处失效与可用回程分别验收"),
    "3A": ("队伍动向、警报与可信向导", "拦截时另留运送可靠线索的人", "按两队截停和可靠定位线索交回验收"),
    "3B": (
        "调查队状态、物资与持续危险",
        "交接治疗与运输，保留后续救治",
        "分别核查送达、调查队脱离及复发条件",
    ),
    "3C": ("消息是否到达、船只是否还在", "使者与执行者分别核定", "按通路开放和两次截停的实际结果结算"),
    "3D": (
        "谁还在危险侧、通路是否开放",
        "开门与接应分工，折返后重查人员",
        "开门成功、撤回与关闭通路分开，消灾另列",
    ),
    "3E": ("俘虏和仪式参与者位置", "分人照看被救者与打断仪式", "实际获救人数与能否重启分别核实"),
    "4A": (
        "巨龙受伤、解缚与接件人状态",
        "安全时换接件人或延后，追击沿用资源",
        "巨龙存活、威胁解除和晶体交接分别核实",
    ),
    "4B": ("人质位置、几方承诺与下一日风险", "核实能否自行营救并继续保护", "脱离拘押与停战履约不互相替代"),
    "4C": ("出口、接收方和剩余人数", "逐批安排护送与往返，留足最后一程", "接收处按不同人员计数"),
    "4D": (
        "两路分工、可见威胁与谁在维持屏障",
        "调整谁先开门，保护接应路线",
        "退路证明、实际撤出、停柱和法师威胁各有时点",
    ),
    "4E": (
        "本级任务物、追兵和交接位置",
        "重新指定携带人，核对前置与资源",
        "逐级检查实际目标，最终胜利仍需满足决战条件",
    ),
    "AUD4": (
        "山路留守、倒地者和近处威胁",
        "救醒后比较撤离动作与留下支援",
        "分人确认安全，另验结盟和传讯石交付",
    ),
    "VEOR4": ("取件、自毁消息、信号和失约", "核实接应人自己能否撤回", "沿用已核准的巨像对照，不重开探索"),
}


def catalogue(pins):
    cards = {str(r["tier"]) + r["id"]: r for r in json.loads(CARDS.read_bytes())["cards"]}
    require(
        len(cards) == 20 and set(cards) | {"VEOR4", "AUD4"} == set(pins) == set(CONDITIONS), "wrong scope"
    )
    for code, (cue, aid, end) in CONDITIONS.items():
        name, path, h = pins[code]
        raw = read(name, path)
        require(digest(raw) == h, "changed section " + code)
        if code in cards:
            target = cards[code]
            require(
                raw["name"].casefold() == target["section"].casefold()
                and path.startswith(f"/adventureData/0/data/{target['chapter']}/")
                and name == "adventure/adventure-" + target["book"] + ".json",
                "wrong chapter",
            )
        status = (
            "replay"
            if code in {"1B", "4D", "AUD4"}
            else "previous"
            if code in earlier.OLD or code == "VEOR4"
            else "criteria"
        )
        yield {
            "card": code,
            "scope": status,
            "name": cards[code]["name"]
            if code in cards
            else {"AUD4": "民团和税站", "VEOR4": "毁灭的巨像"}[code],
            "source": name + "#" + path,
            "cue": cue,
            "response": aid,
            "finish": end,
        }


def historical():
    data = defaultdict(Counter)
    for name, mode, condition, seat, a, b in (*earlier.gate_and_cove(), *earlier.later()):
        for side, x in (("party", a), ("reserve", b)):
            x.check(15)
            own = 1 << seat
            d = data[name, mode, condition, side]
            d.update(
                n=1,
                safe=x.safe.bit_count(),
                dead=x.dead.bit_count(),
                pending=x.open.bit_count(),
                selfSafe=int(bool(x.safe & own)),
                othersSafe=(x.safe & ~own).bit_count(),
                safeWithDead=int(bool(x.safe and x.dead)),
                safeWithPending=int(bool(x.safe and x.open)),
                pendingNoSafe=int(bool(x.open and not x.safe)),
                complete=int(x.safe == 15),
            )
    require({k[0] for k in data} == set(earlier.OLD) - {"1B"}, "missing old evidence")
    for (name, mode, condition, side), d in sorted(data.items()):
        require(
            d["n"] * 4 == d["safe"] + d["dead"] + d["pending"]
            and d["selfSafe"] + d["othersSafe"] == d["safe"]
            and d["n"] == data[name, mode, condition, "reserve"]["n"],
            "unpaired",
        )
        yield {"card": name, "rule": mode, "condition": condition, "side": side, **d}
