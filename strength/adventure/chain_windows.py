"""Check chapter boundaries before accepting a candidate day. No rating path."""

import csv
import json
import sys
from dataclasses import replace
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
from pathlib import Path

from strength.adventure import bank_review as bank
from strength.adventure import chain_catalog
from strength.adventure.field_profiles import require
from strength.adventure.inputs import full_vocabulary
from strength.adventure.live_pilot import sha
from strength.adventure.validation import digest
from strength.resources.cold_cards import options
from strength.storage import ROOT

HERE = Path(__file__).parent
PINS = HERE / "chain_windows.json"
# Preserve alternative endings, non-automatic access and incoming costs.
# Only the reported objective would occupy an assessment slot.
CASES = {
    "hollow": ("带 Serapio 活着见母亲", "受控时身亡也会解除其他人的诅咒。母亲求助法师解除附身另记。"),
    "rhyme": ("压住邪灵并终止诅咒", "书是诱饵。至少千磅重物和实际压中另查，毁书本身不算。"),
    "salvage": ("取回货箱并交还 Aubreck", "搬到甲板和交给小艇是途中节点。倾覆后仍可救箱。"),
    "gold": ("出示证据，让指控进入正式调查", "偷取笔记失败仍拿到纸页。事先鼓励王子能改变结尾。"),
    "miners": ("救出 Wallin、Elise 和 Karthim", "只在尚未升级时测。Verno 已经回镇，已有定位不重复奖励。"),
    "memories": (
        "穿过记忆之路并核实实际得到的情报",
        "重铸龙枪且调查指挥所后才升到九级。区分只要倾听与必须追问才给出的信息。",
    ),
    "shard": ("修复心脏并止震", "持有碎片无法独立修复。核实 Rilago 借助自愿宿主完成接触。"),
    "pages": ("把失窃书页带回烛堡", "祭坛上的书页要实际取走。击败 Bak Mei 不自动交付。"),
    "nightsea": ("取得约定的书并完成委托与返程", "每人可借一条黑贝项链。事前确定受领人，不能合并互斥委托。"),
    "dynasty": ("让皇帝采信指控", "三份独立证据可直接获得采信。两份可以说服。另查供词，不能回去补证。"),
    "pyarados": ("取得民团支持", "按书中顺序先测结盟。另开香炉先行对照，第二项任务在十四级。"),
    "apparatus": ("击败首脑并破坏瘟疫装置", "两项都要完成。晋级在其后，保留进入上层时的人手和资源。"),
    "trapdoor": ("从 C13 的活板门下到通道", "到城堡前检查十八级里程碑，进入隧道后保留现有消耗。"),
    "guardians": (
        "通过守卫区抵达 Z14 门外",
        "实测停在进入最终战前。面对 Szass Tam 时按二十级，不把前室和仪式室当成两次独立出发。",
    ),
    "throne": (
        "营救 Bolvar，击败 Arthas，确认王冠归属",
        "濒临失败时的外援可消除力竭、复活或治疗。三种效果各自核对，不相加。",
    ),
}


def evidence():
    data = json.loads(PINS.read_bytes())
    require(set(data) == set(CASES) | {"aux"}, "unassigned candidate")
    original = {r["id"]: r for r in chain_catalog.catalog() + bank.verify_extra()}
    for key, anchors in data.items():
        for f, ptr, h in anchors:
            require(digest(chain_catalog.read(f, ptr)) == h, "review changed chapter: " + key)
            if key != "aux":
                r = original[key]
                require(
                    f == "adventure/adventure-" + r["book"].lower() + ".json"
                    and ptr.startswith("/adventureData/0/data/" + str(r["chapter"]) + "/entries/"),
                    "foreign chapter",
                )
    require(
        all(chain_catalog.read(f, p)["name"] == "Cloak of the Manta Ray" for f, p, _ in data["aux"][:2]),
        "wrong loan",
    )
    f, p, _ = data["aux"][2]
    require(
        chain_catalog.read(f, p)["name"] == "Reliable Talent" and chain_catalog.read(f, p)["level"] == 7,
        "wrong feature",
    )
    return original


def plan(candidates, tier, *, first="militia"):
    """Keep the previous preview's total and level shares. No extra day for a fork."""
    require(first in ("militia", "censer"), "unknown opening")
    base = bank.schedule(tier, candidates, extend=True)
    days = []
    for day in base.cases:
        if day.key == "pyarados":
            require(day.level == 13 and day.status == "candidate", "wrong level")
            day = replace(
                day,
                chain="pyarados-" + first,
                outcomes=("ally-with-militia" if first == "militia" else "take-censer",),
            )
        days.append(day)
    result = replace(base, cases=tuple(days))
    require(base.allocation() == result.allocation(), "duplicate branch share")
    return result


def mission(level, first):
    require(
        type(level) is int and level in (13, 14) and first in ("militia", "censer"), "wrong mission position"
    )
    if level == 13:
        return first
    return "censer" if first == "militia" else "militia"


def completed(job, *, nor=False, others=0, secured=False):
    require(
        job in ("militia", "censer")
        and type(nor) is bool
        and type(others) is int
        and others >= 0
        and type(secured) is bool,
        "missing mission",
    )
    return (nor and others > 0) if job == "militia" else secured


def gear(issued, active):
    """All four need their own active loan in the no-native-swimmers test."""
    require(
        len(issued) == len(active) == 4 and all(type(x) is bool for x in (*issued, *active)), "four travelers"
    )
    require(all(a <= b for a, b in zip(active, issued)), "unissued item")
    # Printed journey times are distinct from overland speed on a grid.
    return dict(
        necks=sum(active),
        descentMinutes=4 if all(active) else 15,
        trenchMinutes=150 if all(active) else 600,
        missingBreathing=4 - sum(active),
    )


def evidence_count(items):
    allowed = {"papers", "alchemist", "potion", "scale", "spy"}
    require(all(k in allowed for k in items), "unknown evidence")
    return len(set(items))


def hearing(count, confession, appeal):
    """Printed routes only. No ex nihilo second trip to bring more evidence."""
    require(
        type(count) is int
        and 0 <= count <= 4
        and all(isinstance(x, F) and 0 <= x <= 1 for x in (confession, appeal)),
        "invalid hearing",
    )

    def convince(k):
        return F(1) if k >= 3 else appeal if k == 2 else F(0)

    return confession * convince(count + 1) + (1 - confession) * convince(count)


def copy_note(attempt, taken_cleanly):
    require(
        type(attempt) is bool and type(taken_cleanly) is bool and (attempt or not taken_cleanly), "no attempt"
    )
    return dict(hasPage=attempt, dismissed=attempt and not taken_cleanly)


def accusation(backed, support, last):
    require(
        type(backed) is bool and all(isinstance(x, F) and 0 <= x <= 1 for x in (support, last)),
        "unknown proof",
    )
    return support + (1 - support) * last if backed else F(0)


def check(mod, minimum, dc):
    return F(sum(max(d, minimum) + mod >= dc for d in range(1, 21)), 20)


@lru_cache(None)
def speakers(level):
    require(level in (7, 13), "no mixed levels")
    rows = {}
    with full_vocabulary():
        for name in ("Ref", "Bard", "Rogue", "Wizard", "Paladin", "Fighter", "Sorcerer"):
            bodies = options(name, level, 0, 0)
            shapes = set()
            for _, variants in bodies:
                for p in variants:
                    require(p["level"] == level and not p["skillTraits"], "unverified check")
                    shapes.add(
                        tuple(
                            (p["skills"][i], 10 if name == "Rogue" and skill in p["trained"] else 1)
                            for i, skill in [(8, "Persuasion"), (10, "Intimidation")]
                        )
                    )
            rows[name] = sorted(shapes)
    return rows


def speeches():
    out = []
    for level in (7, 13):
        pool = speakers(level)
        for name, shapes in pool.items():
            for own, (fourth, peer) in product(shapes, [(n, p) for n in ["Ref", "Bard"] for p in pool[n]]):
                # Both Guard and Guide have Cha +0, untrained. An explicit
                # ordinary or Bard speaker is always available in this probe.
                for scope in ("personal", "team"):
                    crew = [own] if scope == "personal" else [own, peer]

                    def roll(dc, *, two=False, crew=crew):
                        return max(check(m, base, dc) for s in crew for m, base in (s if two else s[:1]))

                    row = dict(
                        level=level,
                        role=name,
                        bonus=own[0][0],
                        floor=own[0][1],
                        fourth=fourth,
                        peer=peer[0][0],
                        scope=scope,
                    )
                    if level == 7:
                        final = roll(12, two=True)
                        for tag, support in [("missed", F(0)), ("rolled", roll(14)), ("roleplay", F(1))]:
                            out.append(
                                dict(
                                    **row,
                                    context=tag,
                                    information="supported",
                                    probability=float(accusation(True, support, final)),
                                )
                            )
                        out.append(
                            dict(
                                **row,
                                context="roleplay",
                                information="unsubstantiated",
                                probability=float(accusation(False, F(1), final)),
                            )
                        )
                    else:
                        for n in range(4):
                            for available in (True, False):
                                confession = roll(18, two=True) if available and n < 3 else F(0)
                                out.append(
                                    dict(
                                        **row,
                                        context="spy" if available else "absent",
                                        information=str(n),
                                        probability=float(hearing(n, confession, roll(20))),
                                    )
                                )
    return out


def run(folder):
    require(not folder.resolve().is_relative_to(ROOT), "external work only")
    folder.mkdir()
    catalog = evidence()
    extra = bank.candidates()
    entries = []
    for tier in (1, 2, 3, 4):
        p = plan(extra, tier)
        for c in p.cases:
            if c.key not in CASES:
                continue
            row = catalog[c.key]
            entries.append(
                dict(
                    level=c.level,
                    key=c.key,
                    chapter=row["title"],
                    share=str(p.allocation()[c.level, c.key]),
                    objective=CASES[c.key][0],
                    review=CASES[c.key][1],
                    rankEligible=False,
                )
            )
    require(len(entries) == len(CASES), "missing source window")
    require(plan(extra, 3, first="censer").allocation() == plan(extra, 3).allocation(), "extra mass")
    for name, items in [("windows", entries), ("speech", speeches())]:
        with (folder / (name + ".csv")).open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=items[0], lineterminator="\n")
            w.writeheader()
            w.writerows(items)
    summary = dict(
        rankEligible=False,
        fullDayCount=0,
        source=sha(PINS.read_bytes()),
        script=sha(Path(__file__).read_bytes()),
        files={p.name: sha(p.read_bytes()) for p in folder.glob("*.csv")},
    )
    (folder / "audit.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
