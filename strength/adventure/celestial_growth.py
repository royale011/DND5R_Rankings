"""Reassessment-only legal spell career. Preserve the authored choices and the published cards separately."""

import json
import sys
from collections import Counter
from copy import deepcopy
from functools import lru_cache
from pathlib import Path

from strength.adventure import opening_index as opening
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.damage import named_cards as legacy
from strength.damage.store import legacy_imports

PUBLIC = ROOT / "docs/work-notes/celestial-growth-20261226"
SOURCE = "d276c1266d31bc281ffc7fd18b01f6d4c30959c00fc60014e8591d3905d6f8bf"
TABLES = {
    "Bard": "7d0b2de1b92f928da71afe3e37dd2d73d74833456e22a6d61cdad872e93e5279",
    "Sorcerer": "44783c61812fe7964c7b831fa8d2441c503895646085f9f5f29ede6f0ff8fb0d",
    "Warlock": "f324a1fac3383e5164c4f008094ffaec6f89fcaf773ab5b69b5dde1f921297f5",
}
PINS = {
    "class/class-warlock.json#/classFeature/20": "84224b3efbc94e1060cc137dff7032a26d15a6b6ef646eba916800ab3b686f7e",
    "class/class-warlock.json#/subclassFeature/79": "60eb234f95bb61b3fcb6f26a2d7238129f832d456c427e03d66b0099c0745091",
    "class/class-warlock.json#/subclassFeature/80": "f85d1f2e86aae87f51c5b1832281db5da78ff0dfea7c92220379085da4c8eeb3",
    "class/class-sorcerer.json#/classFeature/21": "18207485aa70a0a1806aedd902c083685002e0b3eaf1ed050f03fb0efc861cbc",
    "class/class-bard.json#/classFeature/29": "788e373c6b443ddb4dceb04a7b9ec3068e5058a3f07fbef8fea738d9162f9955",
    "class/class-bard.json#/classFeature/39": "6f4c24731652d3ceed8c87ded2731d0439ef5b389da427d366e75bfc32acbff5",
    "spells/spells-xge.json#/spell/13": "c471dfc333e6cbf87df84b8e44b6816ec4cf67d0e7fcd3bed21dd46561feb8ba",
    "spells/spells-tce.json#/spell/1": "4f71f6340e96d7759b5fd6363f52dede9dbebb8ce03b4caf6c8f1dad4b18ede7",
}
KEY = "build:天界宗主魔契师：The Celestial Generalist（跨版本通才）"
CHOICES = ("Dispel Magic", "Fly", "Hypnotic Pattern")
MENU = (
    "Armor of Agathys",
    "Hellish Rebuke",
    "Invisibility",
    "Misty Step",
    "Suggestion",
    "Counterspell",
    *CHOICES,
    "Banishment",
    "Dimension Door",
    "Jallarzi's Storm of Radiance",
    "Synaptic Static",
    "Hold Monster",
    "Dream",
)
TRICKS = ("True Strike", "Create Bonfire", "Minor Illusion", "Prestidigitation")


@lru_cache(None)
def source():
    for k, h in PINS.items():
        require(digest(read(*k.split("#"))) == h, "changed rule " + k)
    refs = {}
    for cls, h in TABLES.items():
        first = read(f"class/class-{cls.lower()}.json", "/class/1")
        require(first["source"] == "XPHB" and digest(first) == h, "changed class")
        refs[cls] = [0, *first["preparedSpellsProgression"]]
    p = ROOT / "data/strength/inputs/build-manuscripts" / (SOURCE + ".md")
    require(sha(p.read_bytes()) == SOURCE, "check repertoire")
    original = p.read_text().splitlines()
    require(
        all(s in original[90] for s in ("突触静电", "怪物定身术", "梦境术", "炼狱叱喝"))
        and "轰雷剑" in original[88],
        "check manuscript lines",
    )
    legacy_imports()
    rules = legacy.game_spells()
    for spell in (*MENU, *TRICKS, *FILL):
        require("Warlock" in rules[spell][1], "not on list " + spell)
    return refs


def rank(spell):
    return legacy.game_spells()[spell][0]["level"]


def audit(level, cls, spells, lookup):
    # A necessary condition even if an unobserved prior slot had any legal spell.
    budgets = source()[cls]
    cap = min(5 if cls == "Warlock" else 9, (level + 1) // 2)
    named = [lookup[s] for s in spells if lookup[s] > 0]
    require(len(spells) == len(set(spells)), "duplicate selection")
    if any(n > cap for n in named):
        return "over-level", cap, len([n for n in named if n > cap]), 0
    if len(named) > budgets[level]:
        return "capacity", 0, len(named), budgets[level]
    for base in range(2, cap + 1):
        start = base * 2 - 2
        possible = budgets[level] - budgets[start] + level - start
        actual = sum(n >= base for n in named)
        if actual > possible:
            return "growth", base, actual, possible
    return None


FILL = ("Hex", "Comprehend Languages")


def ordinary(wl, focus=CHOICES[0], first=FILL[0]):
    require(
        type(wl) is int and 0 <= wl <= 19 and focus in CHOICES and first in FILL,
        "fixed career required",
    )
    if not wl:
        return ()
    if wl == 1:
        return MENU[:2]
    if wl == 2:
        return MENU[:2] + (first,)
    if wl == 3:
        return MENU[:4]
    if wl == 4:
        return MENU[:5]
    if wl == 5:
        return (*MENU[1:6], focus)
    if wl == 6:
        return MENU[2:9]
    if wl == 7:
        return tuple(n for n in MENU[2:11] if n != "Suggestion")
    if wl == 8:
        return MENU[2:11]
    if wl <= 10:
        return MENU[2:12]
    if wl <= 12:
        return (MENU[0], *MENU[2:12])
    return MENU[: source()["Warlock"][wl]]


def grants(wl):
    table = read("class/class-warlock.json", "/subclassFeature/79/entries/1/rows")
    import re

    return sorted(
        name
        for start, spells in table
        if int(start) <= wl
        for name in re.findall(r"\{@spell ([^|]+)\|XPHB\}", spells)
    )


def revise(raw, focus=CHOICES[0], first=FILL[0]):
    require(
        raw["id"] == KEY
        and raw["variant"] == "default"
        and raw["source_sha256"] == SOURCE,
        "other career",
    )
    level = raw["level"]
    wl = level - 1
    require(
        raw["levels"] == ({"Paladin": 1, "Warlock": wl} if wl else {"Paladin": 1}),
        "different class order",
    )
    budget = source()["Warlock"]
    edited = deepcopy(raw)
    if not wl:
        return edited
    spells = edited["spells"]
    bank = spells["additional_unallocated"]["Warlock"]
    names = ordinary(wl, focus, first)
    last = ordinary(wl - 1, focus, first)
    require(
        len(names) == bank["capacity"] == budget[wl]
        and len(set(last) - set(names)) <= 1
        and all(0 < rank(n) <= bank["ceiling"] for n in names)
        and len(set(names)) == len(names),
        "invalid replacement",
    )
    can = read("class/class-warlock.json", "/class/1/cantripProgression")[wl - 1]
    require(bank["cantrip_capacity"] == can, "wrong cantrips")
    spells["prepared"]["Warlock"] = [*TRICKS[:can], *names]
    spells["always_prepared"]["Warlock"] = grants(wl)
    require(
        not (
            set(spells["prepared"]["Warlock"])
            & set(spells["limited_uses"]["Magic Initiate (Wizard)"])
        ),
        "double cantrip",
    )
    bank["prepared"] = bank["cantrip"] = 0
    if wl >= 3:
        edited["resource_pools"]["healing_light"] = {
            "dice": 1 + wl,
            "die": 6,
            "regain": "long",
            "bonus": True,
            "maximum": max(1, edited["modifiers"]["cha"]),
            "feet": 60,
        }
    spells["selection_basis"] = (
        f"Reassessment only. Manuscript lines 89 and 91. {first} at Warlock 2 only is a temporary study assumption."
    )
    return edited


@lru_cache(None)
def book_levels():
    rows = {}
    for author, entry, expected in (
        (
            "Loot Tavern; Heliana's Guide To Monster Hunting",
            0,
            "fd99d745e0dd17c0af05642b5cc34d92b103d21d12ea46a018e8dc3964a4b2c0",
        ),
        (
            "Ghostfire Gaming; Sebastian Crowe's Guide to Drakkenheim",
            1,
            "e7de196c345b8f5d3bcebed0599c3397e9c17fa5a1713e30bf95d87011a88c87",
        ),
    ):
        row = json.loads(
            (ROOT / "5etools-homebrew/collection" / (author + ".json")).read_bytes()
        )["spell"][entry]
        require(
            row["name"] == "Acid Rain" and digest(row) == expected,
            "check both homonyms",
        )
        rows[row["source"]] = (
            row["level"],
            tuple(v["name"] for v in row["classes"]["fromClassList"]),
            expected,
        )
    return rows


def school_rank(owner, cls, spell, coverage, level):
    if spell != "Acid Rain":
        return coverage[spell]
    book = owner.rsplit("/", 1)[-1]
    require(
        book in book_levels()
        and (
            cls in book_levels()[book][1]
            or (
                cls == "Bard"
                and level >= 10
                and {"Wizard", "Druid", "Cleric"} & set(book_levels()[book][1])
            )
        ),
        "unresolved namesake",
    )
    return book_levels()[book][0]


def check(root):
    rows = []
    counts = Counter()
    namesakes = []
    with opening.full_vocabulary() as m:
        coverage = {name: c["level"] for name, c in m[2].inputs.SPELL.items()}
        for key, role, lv, var, families in opening.records(root):
            if role == "replacement":
                continue
            for weight, (x,) in families:
                if role == "build":
                    raw = legacy.card(root / "cards", key, lv, var)
                    require(
                        x["proof"] == digest(raw), "incompatible incoming manuscript"
                    )
                    classes = raw["spells"]["prepared"]
                else:
                    classes = {x["cls"]: x["release"]}
                for cls, sp in classes.items():
                    if cls not in TABLES:
                        continue
                    n = x["levels"][cls]
                    counts[cls] += 1
                    ranks = {s: school_rank(key, cls, s, coverage, n) for s in sp}
                    issue = audit(n, cls, sp, ranks)
                    if issue is None and audit(n, cls, sp, coverage) is not None:
                        namesakes.append(
                            {
                                "identity": key,
                                "level": n,
                                "proof": x["proof"],
                                "spell": "Acid Rain",
                                "fallback": coverage["Acid Rain"],
                                "printed": ranks["Acid Rain"],
                                "rankEligible": False,
                            }
                        )
                    if issue:
                        reason, rank0, num, cap = issue
                        rows.append(
                            {
                                "identity": key,
                                "variant": var,
                                "totalLevel": lv,
                                "cls": cls,
                                "level": n,
                                "weight": weight,
                                "issue": reason,
                                "rank": rank0,
                                "observed": num,
                                "permitted": cap,
                                "original": x["proof"],
                                "rankEligible": False,
                            }
                        )
    return rows, dict(counts), namesakes


def build(root, out):
    issues, counts, namesakes = check(root)
    chronology = []
    lanes = []
    from strength.damage.named_engine import build_menu

    for lv in range(1, 21):
        old = legacy.card(root / "cards", KEY, lv)
        before = build_menu(old)
        for focus in CHOICES:
            new = revise(old, focus)
            oldsheet = opening.sheet(old, True)
            card = opening.sheet(new, True)
            a = ordinary(lv - 2, focus) if lv >= 2 else ()
            b = ordinary(lv - 1, focus)
            raw = new["spells"]
            chronology.append(
                {
                    "totalLevel": lv,
                    "warlock": lv - 1,
                    "priority": focus,
                    "removed": " / ".join(sorted(set(a) - set(b))),
                    "learned": " / ".join(sorted(set(b) - set(a))),
                    "cantrips": " / ".join(
                        n for n in raw["prepared"].get("Warlock", []) if rank(n) == 0
                    ),
                    "spells": " / ".join(b),
                    "always": " / ".join(grants(lv - 1)),
                    "lost": " / ".join(
                        sorted(set(oldsheet["known"]) - set(card["known"]))
                    ),
                    "gained": " / ".join(
                        sorted(set(card["known"]) - set(oldsheet["known"]))
                    ),
                    "slots": digest([new["spell_slots"], new["pact_slots"]]),
                    "prior": digest(old),
                    "revised": digest(new),
                    "rankEligible": False,
                }
            )
            menu = build_menu(new)
            for lane, s in before.ports.items():
                a0 = [v.name for v in s]
                a1 = [v.name for v in menu.ports[lane]]
                lanes.append(
                    {
                        "level": lv,
                        "priority": focus,
                        "lane": lane,
                        "before": len(s),
                        "after": len(a1),
                        "removed": " / ".join(sorted(set(a0) - set(a1))),
                        "added": " / ".join(sorted(set(a1) - set(a0))),
                        "changed": s != menu.ports[lane],
                        "rankEligible": False,
                    }
                )
    require(
        not out.resolve().is_relative_to(ROOT.resolve()) and not out.exists(),
        "external directory",
    )
    out.mkdir()
    note = {
        "rankEligible": False,
        "checked": counts,
        "program": sha(Path(__file__).read_bytes()),
        "inputs": sha((root / "manifest.json").read_bytes()),
        "rules": PINS,
        "books": book_levels(),
        "tables": [
            save(out, k, rows)
            for k, rows in (
                ("limits", issues),
                ("namesakes", namesakes),
                ("growth", chronology),
                ("menus", lanes),
            )
        ],
    }
    (out / "evidence.json").write_bytes(encode(note))
    print(counts, len(issues), sum(v["changed"] for v in lanes))


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
