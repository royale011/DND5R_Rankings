"""Birth of a field session, never a grant of unobserved progress."""

import json
from dataclasses import dataclass
from functools import lru_cache

from strength.storage import ROOT

from . import current_bank, daystart_scope
from .chain_catalog import read, require
from .validation import digest

HERE = ROOT / "strength/adventure"

# These are comparison boundaries chosen by the project, not claims that
# the source guarantees sleep at the stated place. The labels are readable
# even when extracted into the stand-alone table.
START = {
    "1A": "护送车队出发前",
    "1B": "巨龙之憩出发前",
    "1C": "接到委托，准备赴宴时",
    "1D": "抵村前最后一段行程开始时",
    "1E": "进山整备时",
    "2A": "来袭当日在城中开始活动时",
    "2B": "受雇后首次准备出发时",
    "2C": "首次访问城区前",
    "2D": "起火当日进镇前",
    "2E": "选区进入地城前",
    "3A": "朝前哨出发前",
    "3B": "携带补给出发前",
    "3C": "本次联络两支盟军前",
    "3D": "开始前往裂口时",
    "3E": "向仪式区进发时",
    "4A": "开始进入前室之前",
    "4B": "这一轮谈判开始之前",
    "4C": "X01 复苏前，先核实威胁解除与整备机会",
    "4D": "第 22 层第 19 室成功休整后",
    "frozen": "得知求药委托后出发前",
    "codex": "进馆寻书之前",
    "hollow": "出发寻找 Serapio 时",
    "rhyme": "隔离开始前最近一次有效交接",
    "salvage": "接近目标船只时",
    "spa": "开始查访之前",
    "axe": "开始查访乐器下落之前",
    "gold": "第一次与王子见面前",
    "miners": "进入矿区前",
    "memories": "进入记忆之路前",
    "shard": "开始调查震动之前",
    "express": "乘车出发前",
    "pangil": "调查袭击前",
    "festival": "节庆活动开始前",
    "nightsea": "准备潜入深海时",
    "pages": "动身追查前",
    "colossus": "接近巨像前",
    "pyarados": "动身寻找巡逻队或香炉之前",
    "mark": "察觉印记后第一次出发前",
    "scroll": "护送任务出发前",
    "spire": "朝撤离点进发前",
    "apparatus": "向装置所在地出击前",
    "trapdoor": "进入遭袭的城堡前",
    "guardians": "接近守卫区前",
    "throne": "救援行动开始前",
}
SPECIAL = {
    17: ("阿弗纳斯行程出发前", "交出物品与灵魂钱币，实际取回第七块碎片时才到升级节点。"),
    18: ("从印记城圣所交接时", "查明是否已经失窃。前方直接截获卡斯时不强行转入追踪路线。"),
    19: ("甲壳脊抵达时", "继承 18 级真实的队伍、线索和余量。接战尚未结算时不能跳到已清场。"),
    20: ("终局出发前最后一次有效休整或交接", "可回印记城。另查钟琴上一次使用、下一次黎明、法杖持有与充能。"),
}
SCOPE = ROOT / "docs/work-notes/daystart-20261220/schedule.csv"
DAYS = ROOT / "docs/work-notes/current-bank-20261219/allocation.csv"


@dataclass(frozen=True)
class Entry:
    tier: int
    key: str
    level: int
    start: str
    source: str
    fingerprint: str
    check: str

    def reference(self):
        return f"{self.key}/{self.level}"


@lru_cache(maxsize=1)
def catalogue():
    hints = daystart_scope.inventory()
    original = json.loads((HERE / "companion_levels.json").read_bytes())
    candidates = {x["key"]: x for x in current_bank.candidates() if x["use"] == "模拟题量"}
    issued = {}
    for row in hints:
        k, l = row["key"], row["level"]
        if k in original:
            hint = next(x for x in original[k] if l in x["levels"])
            name = hint["path"].removeprefix("5etools-src/data/")
            pointer = hint["pointer"]
        else:
            v = candidates[k]
            require(v["level"] == l and v["book"].lower() == row["book"], "unreviewed substitution")
            name = "adventure/adventure-" + v["book"].lower() + ".json"
            pointer = v["source"]
        proof = read(name, pointer)
        start, check = SPECIAL[l] if k == "4E" else (START[k], row["review"])
        entry = Entry(row["tier"], k, l, start, name + "#" + pointer, digest(proof), check)
        require((k, l) not in issued, "two starts for one score")
        issued[k, l] = entry
    require(
        len(issued) == 53 and set(START) == {k for k, l in issued if k != "4E"}, "changed policy coverage"
    )
    return issued


@dataclass(frozen=True)
class Trace:
    key: str
    level: int
    # Bound by the caller to the physical opening, build and selected roster.
    party: tuple[str, ...]
    grid: str
    seed: int
    second: int
    digest: str
    continuous: bool = True

    def __post_init__(self):
        require(len(self.party) == 4 and len(set(self.party)) == 4 and all(self.party), "unknown crew")
        require(
            self.grid in ("square", "alternating", "none")
            and type(self.seed) is int
            and type(self.second) is int
            and self.second >= 0
            and type(self.level) is int
            and type(self.continuous) is bool,
            "clock or grid",
        )
        require(
            isinstance(self.digest, str)
            and len(self.digest) == 64
            and all(c in "0123456789abcdef" for c in self.digest),
            "missing proof",
        )


@dataclass(frozen=True)
class Open:
    route: str
    witness: str
    at: int | None
    # A diagnostic may proceed without allowing it into the new ranking.
    continuation: bool = False


def begin(
    entry, party, grid, seed, *, previous=None, received=None, rested=None, standalone=False, advance=False
):
    """Bind a whole incoming state, not an arbitrary choice of its best fields.

    received is a digest of the *actual* payload in the receiving adapter,
    including all tracked HP, slots, items, daily uses, clocks and facts.
    A partial transfer can support a local experiment, never a full reset.
    """
    require(
        tuple(party) == party
        and len(party) == len(set(party)) == 4
        and all(party)
        and grid in ("square", "alternating", "none")
        and type(seed) is int,
        "unknown opening",
    )
    if previous is not None:
        require((previous.party, previous.grid, previous.seed) == (party, grid, seed), "swapped campaign")
        if advance:
            require(
                (previous.key, previous.level, entry.key, entry.level) == ("4E", 18, "4E", 19),
                "no verified advancement rule",
            )
        else:
            require(
                (entry.key, entry.level) == (previous.key, previous.level), "different day or unearned level"
            )
        # Even an available rest cannot supersede a recorded journey. A later
        # rest must be an event on the same clock.
        require(received is not None and digest(received) == previous.digest, "changed balances")
        return Open(
            "carry" if previous.continuous else "fragment",
            previous.digest,
            previous.second,
            previous.continuous,
        )
    require(received is None and not advance, "lost predecessor")
    if not standalone:
        return Open("unresolved", "", None)
    if not rested or set(rested) != set(party) or any(v is not True for v in rested.values()):
        return Open("unresolved", "", None)
    return Open("independent", entry.reference() + "@" + entry.start, 0)


def coverage():
    data = []
    parties = ("member-1", "member-2", "member-3", "member-4")
    rest = dict.fromkeys(parties, True)
    for e in catalogue().values():
        for m in ("square", "alternating"):
            example = {"at": 520, "resource": "previous", "origin": e.reference()}
            t = Trace(e.key, e.level, parties, m, 0, 520, digest(example))
            require(
                begin(e, parties, m, 0, standalone=True, rested=rest).route == "independent"
                and begin(e, parties, m, 0, previous=t, received=example, standalone=True, rested=rest).at
                == 520
                and begin(e, parties, m, 0, standalone=True, rested=rest | {parties[1]: False}).at is None
                and begin(e, parties, m, 0).at is None,
                "origin precedence",
            )
        data.append(
            {
                "tier": e.tier,
                "level": e.level,
                "task": e.key,
                "anchor": e.start,
                "reference": e.source,
                "sha256": e.fingerprint,
                "requirements": e.check,
                "paired": 2,
                "full": False,
            }
        )
    return data


@dataclass(frozen=True)
class Chime:
    """Possession and recharge are separate facts. An elapsed rest is never an item receipt."""

    holder: str | None
    used: int | None
    observed_ready: bool
    dawn: int | None = None

    def ready(self, who, at):
        require(type(at) is int and at >= 0 and who, "unknown turn")
        require(
            all(v is None or type(v) is int and v >= 0 for v in (self.used, self.dawn)), "unknown history"
        )
        if self.holder != who:
            return False
        if self.used is None:
            return self.observed_ready or self.dawn is not None and self.dawn <= at
        require(self.used <= at, "future payment")
        return self.dawn is not None and self.used < self.dawn <= at

    def spend(self, who, at):
        require(self.ready(who, at), "need the chime and an actual charge")
        return Chime(who, at, False, self.dawn)

    def observe_dawn(self, at):
        require(type(at) is int and at >= 0 and (self.dawn is None or at > self.dawn), "invalid dawn")
        return Chime(self.holder, self.used, self.observed_ready, at)


def chime_panel():
    # Tests of the boundary only. Neither access nor a favorable ruling
    # on Legendary Resistance proves a successful banishment.
    at = 120
    fresh = Chime("Rogue", None, True)
    spent = fresh.spend("Rogue", at)
    return [
        {
            "condition": name,
            "held": int(c.holder == "Rogue"),
            "used": c.used,
            "dawn": c.dawn,
            "at": now,
            "ready": int(c.ready("Rogue", now)),
        }
        for name, c, now in (
            ("permission", Chime(None, None, False), at),
            ("unverified", Chime("Rogue", None, False), at),
            ("ready", fresh, at),
            ("same-fight", spent, at + 6),
            ("short-rest", spent, at + 3600),
            ("long-rest-without-dawn", spent, at + 28800),
            ("later-dawn", spent.observe_dawn(at + 1800), at + 1800),
            ("used-after-dawn", fresh.observe_dawn(90).spend("Rogue", at), at + 7200),
        )
    ]
