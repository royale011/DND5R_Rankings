"""Resolve the current assessment target *after* choosing a slot, never from a historical title."""

from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from types import MappingProxyType

from strength.adventure import (
    chain_windows,
    chapter_endings,
    continuity_start,
    current_bank,
    day_ranges,
    lily_goals,
    review_scope,
)
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest
from strength.contracts import GROUP_WEIGHTS
from strength.score_ranges import Span

# These are short labels for the review queue. They do not replace each part's predicate.
LABELS = {
    "1A": "交清一车完整货物，救回希尔达",
    "1B": "安全抵达通风口、排烟，实际收到菌民赠礼",
    "1C": "午夜前交出完整未孵化的蛋，另查四人是否免于扣押",
    "1D": "疏散两批村民，确认尚能出动的守军收到求援",
    "1E": "原队进入山门守备区并能撤出",
    "2A": "令城镇保有或夺回遗物，疏散两批居民并把敌情送到城防",
    "2B": "让居民通过三条路线，控制装置",
    "2C": "取到两份有效见证，纠正被改写的功绩",
    "2D": "按活着抵达安全区的人次结算，宝石按时离湾后实际装回",
    "2E": "使两处节点失效，把仍可使用的路线交给后援",
    "3A": "实际阻断两支队伍，取得可靠的下一据点定位线索",
    "3B": "核实守卫、撤离、补给和地区灾变源头",
    "3C": "开通盟军通路，各自及时截下两艘运输船",
    "3D": "如期开门、撤回队伍、查明侵蚀源并关闭通路",
    "3E": "救出俘虏，阻止仪式并处理增援",
    "4A": "营救巨龙，解除威胁，实际交付任务物品",
    "4B": "履行交易、释放或救出人质，核实双方执行停战",
    "4C": "核实先导和断后部队，另逐人核实一千人通过",
    "4D": "阻止工坊产生施法魔像，验证原队可同时撤离，阻止金属法师脱身",
    ("4E", 17): "实际取回第七块碎片，另查救出独角兽",
    (
        "4E",
        18,
    ): "在圣所击败卡斯、保全法杖并获知地点，或实际追踪至甲壳脊。玛莱娜的秘密另计",
    ("4E", 19): "从卡斯处确知仪式地点，另查重新封印米斯卡",
    ("4E", 20): "拆除三处半位面并实际放逐维克那",
}
CLOSE = {
    "spire": (
        "清出可供飞艇安全停靠的 L7，全队抵达 P1",
        "两项各半。继承人员、伤势、资源与时刻。登船另记，允许分批或改走飞行、传送。须核实最后一人到达时原队四人均已在上层。",
    ),
    "rhyme": (
        "按原作把邪灵重新封入书中并终止诅咒",
        "处理魅惑、暂时压制和最终封印分开。原书被毁时还须核实附近可供封入的书。",
    ),
    "shard": (
        "逐个释放四位同伴的灵魂，Rilago 借助自愿宿主修复心脏",
        "只试原作合作路线。释放四人合计四分之一，另看实际修复和止震。",
    ),
    "salvage": (
        "把装有有效票据和契约的箱子交还 Aubreck",
        "搬上甲板或交接到小艇仍有后续。沉船不是自动失败。",
    ),
    "axe": (
        "将 Golden Axe 实际归还 Frody",
        "保有乐器和归还分别判定。不能用取得乐器重复计分。",
    ),
    "pages": (
        "把失窃书页完整交回烛堡的守书人",
        "拿到祭坛上的书页后仍要交回。击倒敌人不自动取件。",
    ),
    "express": (
        "按金库委托交付三个完整真名",
        "确保能记录和传达声音、表情与动作。三项等份试算，其他委托另列。",
    ),
    "codex": (
        "按寻书委托，把《天界秘典》实际交还 Vasil",
        "试算只用金库委托。停止仪式、Markos 本人或遗体到家、家族出资复活分别核实，另一个委托不叠加。",
    ),
    "hollow": (
        "核实解除受害者的诅咒、消灭邪魔和 Serapio 活着见到母亲",
        "解咒和消灭邪魔各占 25%，把 Serapio 活着送到母亲身边占 50%。三个目标对两队相同，事先是否接下母亲的委托只影响当时的选择。大法师实际解咒才计，等待与病患伤亡另记。",
    ),
    "frozen": (
        "在有效时间内把解药送到村里，分别核实四名家人是否服药",
        "Irven、Fenton、Honor、Magic 各占四分之一试算。另查全家获救。取药、队员自用、送达、服用分记。",
    ),
    "miners": (
        "分别救出 Wallin、Elise、Karthim",
        "只测首次面对碎片守卫前。三名矿工确认脱险各占三分之一试算。向 Halia 报告和矿脉分成另记。",
    ),
    "colossus": (
        "带齐第二、第三块碎片，实际通过椭圆门返回印记城",
        "取得第三块是升级和自毁节点。先核实可以到达的下层回援。未经证实的上层后续保留未决。",
    ),
    "pyarados": (
        "逐人确认山路脱险，解除威胁、实际结盟并交付传讯石",
        "山路救援 25%、交石 75% 仅供试算。香炉不能替同一队同时得分。",
    ),
}
# A published day reward is never inferred from a source pointer or a successful partial experiment.
PILOTS = {
    "spire": (("dock", F(1, 2)), ("ascent", F(1, 2))),
    "rhyme": (("bound", F(1)),),
    "shard": tuple((f"spirit/{i}", F(1, 16)) for i in range(1, 5))
    + (("repair", F(3, 4)),),
    "salvage": (("delivery", F(1)),),
    "axe": (("delivery", F(1)),),
    "pages": (("delivery", F(1)),),
    "express": tuple((k, F(1, 3)) for k in ("Karnyros", "Errtok", "Hexalanthe")),
    "codex": (("book", F(1)),),
    "hollow": (("ends", F(1, 4)), ("defeated", F(1, 4)), ("delivered", F(1, 2))),
    "frozen": tuple(
        ("cured/" + p, F(1, 4)) for p in ("Irven", "Fenton", "Honor", "Magic")
    ),
    "miners": tuple(("safe/" + p, F(1, 3)) for p in ("Wallin", "Elise", "Karthim")),
    "colossus": (("delivery", F(1)),),
    "pyarados": (
        ("Yaris", F(1, 12)),
        ("Tilda", F(1, 12)),
        ("Ezkaar", F(1, 12)),
        ("alliance-and-stone", F(3, 4)),
    ),
}


@dataclass(frozen=True)
class Target:
    key: str
    level: int
    tier: int
    book: str
    chain: str
    start: str
    goal: str
    scope: str
    proof: str
    source: str
    source_digest: str
    weight: F
    kind: str
    parts: tuple[tuple[str, F], ...]
    choices: tuple[tuple[str, tuple[tuple[str, F], ...]], ...] = ()

    @property
    def units(self):
        return len(self.parts)

    @property
    def primary(self):
        return lily_goals.PRIMARY if self.choices else None

    def allocation(self, policy=None):
        if policy is None:
            return self.parts
        require(
            type(policy) is str and policy in dict(self.choices), "inapplicable policy"
        )
        return dict(self.choices)[policy]

    def __post_init__(self):
        require(
            self.kind in ("registered", "pilot", "pending")
            and bool(self.parts) == (self.kind in ("registered", "pilot"))
            and bool(self.choices) == ((self.level, self.key) == (5, "spa"))
            and self.start
            and self.goal
            and self.scope
            and self.proof
            and 0 < self.weight <= 1,
            "missing task",
        )
        if self.choices:
            require(
                self.kind == "pilot"
                and self.parts == lily_goals.MAIN_PARTS
                and self.choices == lily_goals.PLANS,
                "unverified comparison",
            )
        checks = (
            [parts for _, parts in self.choices]
            if self.choices
            else [self.parts]
            if self.parts
            else []
        )
        for parts in checks:
            require(
                len(dict(parts)) == len(parts)
                and all(t and isinstance(q, F) and q > 0 for t, q in parts)
                and sum(dict(parts).values()) == 1,
                "unpriced outcome",
            )

    @property
    def signature(self):
        spec = [
            self.key,
            self.level,
            self.tier,
            self.book,
            self.chain,
            self.start,
            self.goal,
            self.scope,
            self.proof,
            self.source,
            self.source_digest,
            str(self.weight),
            self.kind,
            [[k, str(w)] for k, w in self.parts],
        ]
        if self.choices:
            spec.append(
                [
                    [name, [[k, str(p)] for k, p in parts]]
                    for name, parts in self.choices
                ]
            )
        return digest(spec)

    def value(self, results, *, policy=None):
        parts = self.allocation(policy)
        if self.choices:
            lily_goals.validate(results)
        # Only a scene-specific adjudicator may set False. Absence of a completed
        # mission, or following a branch that bypasses this condition, is not False.
        require(
            parts
            and type(results) is dict
            and set(results) == set(dict(parts))
            and all(type(v) is bool or v is None for v in results.values()),
            "unreviewed, missing, or other goal",
        )
        if self.key in ("pangil", "hollow"):
            later, prior = (
                ("saved", "cleared") if self.key == "pangil" else ("defeated", "ends")
            )
            require(
                (results[later] is not True or results[prior] is True)
                and (results[prior] is not False or results[later] is False),
                "impossible linked outcomes",
            )
        if self.kind == "registered":
            return Span(*review_scope.confirmed_bounds(self.key, self.level, results))
        low = sum((w for k, w in parts if results[k] is True), F())
        left = sum((w for k, w in parts if results[k] is None), F())
        return Span(low, low + left)


@lru_cache(maxsize=1)
def targets():
    book = {v["key"]: v for v in current_bank.candidates() if v["use"] == "模拟题量"}
    stages = continuity_start.catalogue()
    evidence = chapter_endings.verify()
    require(
        chapter_endings.CASES.keys() <= book.keys()
        and not (CLOSE.keys() & chapter_endings.CASES.keys()),
        "duplicate trial",
    )
    for k, (file, section, _) in evidence.items():
        resource, branch = current_bank.source(book[k])
        require(
            file == f"adventure/adventure-{resource}.json"
            and section == f"/adventureData/0/data/{branch}",
            "changed chapter",
        )
    earlier = {
        (t["task"], int(t["level"])): t
        for t in data(
            continuity_start.ROOT / "docs/work-notes/continuity-20261220/scope.csv"
        )
    }
    schedule = dict(day_ranges.days(20))
    active = {}
    for tier in range(1, 5):
        plan = current_bank.plan(tier)
        for unit in plan.cases:
            tag, n = unit.key, unit.level
            anchor = stages[tag, n]
            prior = earlier[tag, n]
            require(
                anchor.tier == tier
                and anchor.source == prior["reference"]
                and anchor.fingerprint == prior["sha256"]
                and anchor.start == prior["anchor"]
                and tag not in current_bank.EXCLUDED,
                "unknown entry",
            )
            limit = anchor.check
            if tag == "4E" and n == 18:
                limit = "无须先起疑就能自己保管或留守。击败、保杖、获知地点须齐备，或在失窃后实际追到甲壳脊。卡斯空手离去时须验证去向、保住法杖且实际追到。三条路只计一份。"
            if tag == "4E" and n == 19:
                limit = "已走过的路保留前段支出。若跳章或未发生破封，整对另用同一条件比较，不能单方恢复或自动加分。"
            choices = ()
            if unit.status == "reference":
                k = (tag, n) if tag == "4E" else tag
                description = LABELS[k]
                kind = "registered"
                selector = tag if tag != "4E" else f"4E.{n}"
                definition = review_scope.shapes()[selector][0]
                proof = definition["source"]
                parts = tuple(review_scope.weights(tag, n).items())
            else:
                candidate = book[tag]
                require(
                    candidate["level"] == n and candidate["book"].lower() == unit.book,
                    "wrong chapter",
                )
                if tag == "spa":
                    require(n == 5, "wrong chapter")
                    description = "查明变貌交易，逐人核实解咒与脱险"
                    limit += " 主评四人等份，每人占 25%。解咒先计本人份额的 25%，真正脱险再计 75%。优先找回法萨科斯只作对照。"
                    kind = "pilot"
                    parts = lily_goals.MAIN_PARTS
                    choices = lily_goals.PLANS
                    proof = "lily_goals.py"
                elif tag in chapter_endings.CASES:
                    lv, description, note, parts = chapter_endings.CASES[tag]
                    require(n == lv, "different trial level")
                    limit += " " + note
                    kind = "pilot"
                    proof = "chapter_endings.py"
                elif tag in CLOSE:
                    description, limit = CLOSE[tag]
                    parts = PILOTS[tag]
                    kind = "pilot"
                    proof = {
                        "colossus": "carrier_costs.py",
                        "spire": "spire_delivery.py",
                        "pyarados": "continuation_review.py",
                        "frozen": "patient_delivery.py",
                        "miners": "patient_delivery.py",
                        "codex": "hook_choices.py",
                        "hollow": "hollow_rulings.py",
                        "rhyme": "spirit_cases.py",
                        "shard": "spirit_cases.py",
                        **dict.fromkeys(
                            ("salvage", "axe", "express", "pages"), "quest_returns.py"
                        ),
                    }[tag]
                    if tag == "pyarados":
                        require(
                            unit.chain == "pyarados-militia",
                            "censer is a separate condition",
                        )
                else:
                    description, note = chain_windows.CASES.get(
                        tag, (candidate["goal"], candidate["limit"])
                    )
                    if note and note != limit:
                        limit += " " + note
                    kind = "pending"
                    parts = ()
                    proof = (
                        "chain_windows.json"
                        if tag in chain_windows.CASES
                        else "chain_catalog.py"
                    )
            require(
                (review_scope.HERE / proof).is_file()
                and (n, tag) not in active
                and schedule[n, tag] == plan.allocation()[n, tag],
                "wrong case identity",
            )
            active[n, tag] = Target(
                tag,
                n,
                tier,
                unit.book,
                unit.chain,
                anchor.start,
                description,
                limit,
                proof,
                anchor.source,
                anchor.fingerprint,
                schedule[n, tag],
                kind,
                parts,
                choices,
            )
    require(
        active.keys() == schedule.keys()
        and set(earlier) == set(stages) == {(k, n) for n, k in active}
        and set(book) == {t.key for t in active.values() if t.kind != "registered"},
        "incomplete schedule",
    )
    return MappingProxyType(active)


def current(level, key):
    require(
        type(level) is int and type(key) is str and (level, key) in targets(),
        "no admission for this level and goal",
    )
    return targets()[level, key]


def budget(level, key, cap=20):
    """Maximum change in this team's contribution, before subtracting the reserve. No grade conversion."""
    current(level, key)
    shares = dict(day_ranges.days(cap))
    require((level, key) in shares, "unpublished level")
    return shares[level, key] * F(str(GROUP_WEIGHTS["days"])) * 100
