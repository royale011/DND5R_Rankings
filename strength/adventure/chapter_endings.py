"""Bounded trials of the written endings. No campaign choices or success rates are inferred here."""

import json
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

from strength.adventure import goldwarren_inquiry as mine
from strength.adventure import sanctum_gates as gates
from strength.adventure.chain_catalog import read, require
from strength.adventure.validation import digest

# Trial allocation only. Explicitly separate two missions from two steps toward
# one outcome. Alternate contracts never add to this table.
CASES = {
    "gold": (
        7,
        "核实对两人的指控，正式拘捕 Kirina 并开始调查",
        "仍核查证言送达、反驳和离场时点。盗取纸页、问出口供或仅仅提出指控均不等于立案。",
        (("inquiry", F(1)),),
    ),
    "memories": (
        8,
        "走出记忆之路，确认军队动向和高塔原先的用途",
        "试算通行一半，驻军与疑似指挥所、高塔用途各四分之一。听取说明与主动追问分开，也接受独立查实。",
        (("cross", F(1, 2)), ("post", F(1, 4)), ("tower", F(1, 4))),
    ),
    "pangil": (
        10,
        "查明原因并回报，核实 Pangil ng Buwan 解除腐化和安全脱险",
        "真实报告获认可占 50%，龙还活着时解除腐化占 12.5%，确认脱险再计 37.5%。死亡后仍可据实报告。已经完成的成果保留，居民与后续伤亡另列。",
        (("report", F(1, 2)), ("cleared", F(1, 8)), ("saved", F(3, 8))),
    ),
    "festival": (
        11,
        "处理灰烬继承者的威胁，再完成所选一方的委托",
        "先后两项暂等份。保护监禁与营救各自比较，按真正承诺与实际交代核实。活捉另记。",
        (("ashes", F(1, 2)), ("client", F(1, 2))),
    ),
    "nightsea": (
        12,
        "带回两本石书，按所接受的委托实际交付",
        "同一对事先分别固定受领方。另查抄录同意与一周时间，承诺或离开沉船都不能替代交付。",
        (("books", F(1)),),
    ),
    "mark": (
        14,
        "终止全队的抄写员印记",
        "实付并生效的祈愿术或真正消灭 Nintra。降至零生命后仍要带印记者在复原前熄烛。",
        (("freed", F(1)),),
    ),
    "scroll": (
        15,
        "核实 Hamukai 到达极乐境，卷轴确实得到保管",
        "按魔像的使命核对原书两种到达方式。开棺、暂时保有卷轴或打败巫妖龙都不代替终点。",
        (("protected", F(1)),),
    ),
    "apparatus": (
        17,
        "击败普崔塞德教授并摧毁瘟疫装置",
        "须有最终战果及装置被毁的凭据。取得 P1 传送点、使用与休整分别记录。",
        (("stopped", F(1)),),
    ),
    "trapdoor": (
        18,
        "通过 C13 活板门进入通道",
        "沿用 4B 后续，城堡前按实际晋级。获知口令与开启通路不代表已通过。",
        (("through", F(1)),),
    ),
    "guardians": (
        19,
        "通过守卫区到 Z14 入口",
        "沿用进入地道的消耗。问路、开锁、只打败守卫不自动抵达。Z14 内另按二十级。",
        (("threshold", F(1)),),
    ),
    "throne": (
        20,
        "击败阿尔萨斯，救出伯瓦尔并完成王冠交接",
        "三项须同时满足才确认完整结局。锁链释放不重复奖励，其他独立结果和圣光介入另列。",
        (("ended", F(1)),),
    ),
}


@lru_cache(None)
def verify():
    refs = json.loads(Path(__file__).with_name("ending_sources.json").read_bytes())
    require(set(refs) == set(CASES) | {"spire"}, "unreviewed chapter")
    for name, (file, base, sections) in refs.items():
        require(file.startswith("adventure/adventure-") and sections, "invalid chapter")
        for path, checksum in sections.items():
            key = base + "/entries/" + path.replace("/", "/entries/")
            require(
                digest(read(file, key)) == checksum,
                "recheck source: " + name + " " + path,
            )
    require(
        digest(read("variantrules.json", "/variantrule/19"))
        == "9ee0d040d192e24cf261212d94c4cfd1f7d39fcd47816f6b2ffecb2dcd3e4b22",
        "check object immunities",
    )
    gates.verify()
    return refs


def check(*flags):
    require(all(type(v) is bool for v in flags), "unobserved event")


def moment(*ticks):
    require(all(type(t) is int and t >= 0 for t in ticks), "invalid time")


def result(achieved, closed):
    """An uncompleted attempt with a real continuation is still open."""
    check(achieved, closed)
    return True if achieved else False if closed else None


def inquiry(order, *, in_custody, launched, closed):
    check(in_custody, launched, closed)
    require(
        isinstance(order, mine.Order)
        and order.result
        in ("detained", "left", "closed", "lead", "awaiting", "absent"),
        "unknown order",
    )
    require(
        not in_custody or (order.held and order.hearing is not None), "not in custody"
    )
    require(not launched or in_custody, "no formal arrest")
    return {"inquiry": result(launched, closed or order.result in ("left", "closed"))}


def memories(*, outside, heard, asked, found_post, found_tower, closed):
    # heard means actually listening to Demelin's account. The history book
    # in M8 doesn't convey her observations about current occupations.
    check(outside, heard, asked, found_post, found_tower, closed)
    return {
        "cross": result(outside, closed),
        "post": result(heard or found_post, closed),
        "tower": result((heard and asked) or found_tower, closed),
    }


def blisters(hits):
    """Hits are already resolved on legal object targets. Each pool has its own HP."""
    remaining = [30] * 4
    for i, amount, kind in hits:
        require(
            type(i) is int
            and 0 <= i < 4
            and type(amount) is int
            and amount >= 0
            and kind
            in {
                "acid",
                "cold",
                "fire",
                "force",
                "lightning",
                "necrotic",
                "poison",
                "psychic",
                "radiant",
                "thunder",
                "bludgeoning",
                "piercing",
                "slashing",
            },
            "unconfirmed target or damage",
        )
        factor = (
            0
            if kind in ("acid", "necrotic", "psychic", "poison")
            else 2
            if kind in ("fire", "radiant")
            else 1
        )
        remaining[i] = max(0, remaining[i] - amount * factor)
    return tuple(remaining)


def hunters(*, arrived, stood_down, unable):
    check(arrived, stood_down)
    require(
        type(unable) is frozenset
        and all(type(i) is int and 0 <= i < 5 for i in unable),
        "duplicate hunter",
    )
    return 10 * (5 - len(unable)) if arrived and not stood_down else 0


def pangil_facts(*, alive, cleared_alive, secured, accepted, accounted, closed):
    """Chronological facts. Stabilization alone does not settle an ongoing pursuit."""
    check(alive, cleared_alive, secured, accepted, accounted, closed)
    require(not secured or cleared_alive, "unconfirmed clearance")
    require(
        not accepted or accounted and (cleared_alive or not alive), "incomplete account"
    )
    return {
        "report": result(accepted, closed),
        "cleared": result(cleared_alive, closed or not alive),
        "saved": result(secured, closed or not alive),
    }


def pangil(hits, *, alive, cleared_alive, secured, accepted, accounted, closed):
    destroyed = not any(blisters(hits))
    require(
        (not cleared_alive or destroyed)
        and (not (alive and destroyed) or cleared_alive),
        "verify four objects and life at clearance",
    )
    return pangil_facts(
        alive=alive,
        cleared_alive=cleared_alive,
        secured=secured,
        accepted=accepted,
        accounted=accounted,
        closed=closed,
    )


def festival(*, side, neutralized, escaped, reunited, held, reported, closed):
    check(neutralized, escaped, reunited, held, closed)
    require(
        side in ("Artavazda", "Laleh") and reported in (None, "Artavazda", "Laleh"),
        "choose a real commission",
    )
    require(
        not (held and escaped) and (not reunited or escaped), "contradictory detention"
    )
    done = held if side == "Artavazda" else escaped and reunited
    return {
        "ashes": result(neutralized, closed),
        "client": result(done and reported == side, closed),
    }


TOMES = frozenset(("Aegis", "Blackmist"))
CLIENTS = frozenset(("Atiba-Pa", "Djeneba", "Zisatta", "Broumane"))


@dataclass(frozen=True)
class Return:
    recovered: frozenset
    left: int
    arrived: int
    given: int
    recipient: str
    originals: frozenset

    def verdict(self, appointed, *, closed):
        check(closed)
        moment(self.left, self.arrived, self.given)
        require(
            appointed in CLIENTS
            and self.recipient in CLIENTS
            and self.left < self.arrived <= self.given
            and type(self.originals) is type(self.recovered) is frozenset
            and self.originals <= self.recovered <= TOMES,
            "unproved delivery",
        )
        return {
            "books": result(
                self.originals == TOMES and appointed == self.recipient, closed
            )
        }


def copied(*, consent, available, complete, departed, in_hand):
    # Separate secondary promise in Janya. No second award for the same originals.
    check(consent)
    moment(available, complete, departed)
    require(
        type(in_hand) is frozenset
        and in_hand <= TOMES
        and available <= complete <= departed,
        "impossible copy",
    )
    return consent and in_hand == TOMES and complete - available >= 7 * 86400


def mark_level(dawns, totals):
    moment(dawns)
    require(
        type(totals) is tuple and all(type(v) is int for v in totals), "missing saves"
    )
    checks = iter(totals)
    stage = 1
    for _ in range(dawns // 3):
        if stage == 5:
            break
        value = next(checks, None)
        require(value is not None, "missing save at third dawn")
        stage += int(value < 20)
    require(next(checks, None) is None, "spurious save")
    return stage


def mark(*, wish_ended, dropped, candles_out, marked, closed):
    """Times in elapsed seconds, given an actual summoning. Values use an already verified order of events."""
    check(wish_ended, marked, closed)
    if dropped is not None:
        moment(dropped)
    if candles_out is not None:
        moment(candles_out)
        require(
            dropped is not None and candles_out >= dropped, "not the concluding step"
        )
    destroyed = candles_out is not None and marked and candles_out - dropped < 3600
    return {"freed": result(wish_ended or destroyed, closed)}


def scroll(*, reached, holder, sealed, wish_saved, closed):
    """sealed describes passage through the portal, not the later opening by the solars."""
    check(reached, sealed, wish_saved, closed)
    require(
        holder in ("prince", "solars", "party", "dracolich", "tomb", None),
        "unknown recipient",
    )
    require(not (sealed and wish_saved), "mutually exclusive printed endings")
    secured = (sealed and holder == "solars") or (wish_saved and holder == "prince")
    return {"protected": result(reached and secured, closed)}


def plague(*, defeated, destroyed, closed):
    check(defeated, destroyed, closed)
    return {"stopped": result(defeated and destroyed, closed)}


def passage(day, trace):
    require(
        isinstance(trace, gates.Transit)
        and day in ("trapdoor", "guardians")
        and trace.level == CASES[day][0],
        "wrong chapter",
    )
    return {CASES[day][3][0][0]: trace.outcome()}


def throne(*, arthas_dead, bolvar_safe, successor_sworn, crowned, closed):
    check(arthas_dead, bolvar_safe, successor_sworn, closed)
    require(crowned in (None, "Tirion", "Bolvar", "adventurer"), "unknown heir")
    require(crowned != "Bolvar" or bolvar_safe, "unavailable successor")
    return {
        "ended": result(
            arthas_dead and bolvar_safe and successor_sworn and crowned is not None,
            closed,
        )
    }


def airship(*, dock_safe, boarded, upper, closed):
    """Retain both questions until their actual effects can be compared."""
    check(dock_safe, boarded, upper, closed)
    return {
        "commission": result(dock_safe and boarded, closed),
        "dock": result(dock_safe, closed),
        "ascent": result(upper, closed),
    }
