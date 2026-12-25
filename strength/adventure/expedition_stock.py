"""Bind physical equipment before admitting a L13 travel control for additional published classes."""

import json
from collections import Counter
from functools import lru_cache
from pathlib import Path

from strength.adventure import inputs
from strength.adventure import opening_kit as kit
from strength.adventure.chain_catalog import read, require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest

BLOOD = "Blood Hunter"
MONSTER = "Monster Hunter"
RANGER = "Ranger (Revised)"
MAGUS = "Magus"
FISTS = "Pugilist"
KNIGHT = "Illrigger"
BOUND = (BLOOD, MONSTER, RANGER, MAGUS, FISTS, KNIGHT)
HOLD = {
    "Mystic": "simple-choice-and-disciplines",
    "Psion": "simple-choice-and-psionic-cost",
    "Tamer": "simple-choice-and-companion",
    "Kindred": "finesse-and-clan-weapon",
    "Warlord": "subclass-training-and-shield",
    "Gunslinger": "firearm-reload-and-melee",
}
LIMIT = 525000
ARM = {"Longsword": 118, "Javelin": 96, "Rapier": 157, "Dagger": 49, "Longbow": 115}
gear = kit.gear
PACK = "Explorer's Pack"


def guard(cls):
    if cls in BOUND:
        return "priced"
    if cls in HOLD:
        return HOLD[cls]
    require(
        cls in ("Spellcaster Sidekick", "Expert Sidekick", "Warrior Sidekick"),
        "new class",
    )
    return "creature-template-and-actual-hands"


@lru_cache(None)
def source():
    with inputs.full_vocabulary() as modules:
        roster = modules[0]
        body = __import__("physiology")
        require(
            Path(body.__file__).resolve()
            == ROOT / "docs/work-notes/published-coverage/physiology.py",
            "wrong training",
        )
        witnesses = {}
        classes = {}
        approved = {}
        for k, v in roster.items():
            if not v.base or v.cls not in (*BOUND, *HOLD, *body.SIDEKICKS):
                continue
            if v.cls == "Blood Hunter" and v.source != "BH2022":
                continue
            require(v.cls not in classes, "ambiguous source")
            doc = v.path.resolve().relative_to(ROOT)
            raw = json.loads((ROOT / doc).read_text(encoding="utf-8-sig"))
            classes[v.cls] = raw
            witnesses[v.cls] = {
                "subject": k,
                "file": str(doc),
                "hash": sha((ROOT / doc).read_bytes()),
                "armor": v.obj.get("startingProficiencies", {}).get("armor", []),
                "weapons": v.obj.get("startingProficiencies", {}).get("weapons", []),
            }
            if v.cls in BOUND:
                for mode in ("", "魔刃", "守阵", "int/弓", "wis/弓"):
                    stats = body.scores(v.cls, 13, mode, 0)
                    stamp = v.cls, tuple((n - 10) // 2 for n in stats)
                    require(
                        approved.setdefault(stamp, stats[0]) == stats[0],
                        "ambiguous Strength",
                    )
        require(len(classes) == 15, "other publication")
    for name in BOUND:
        training = witnesses[name]
        require(
            "simple" in training["weapons"]
            and (
                name == FISTS
                or "martial" in training["weapons"]
                and "medium" in training["armor"]
            ),
            "wrong kit",
        )
        if name in (BLOOD, KNIGHT, MAGUS):
            require("shield" in str(training["armor"]).lower(), "shield")
    b = classes[BLOOD]
    rite = b["classFeature"][2]
    style = b["classFeature"][3]
    require(
        rite["name"] == "Crimson Rite"
        and all(
            s in str(rite["entries"])
            for s in (
                "bonus action",
                "one weapon you're holding",
                "short or long rest",
                "can't be reduced",
                "Rite of the Flame",
            )
        )
        and b["class"][0]["classTableGroups"][0]["rows"][12][0]["toRoll"]
        == [{"number": 1, "faces": 8}]
        and b["subclassFeature"][2]["name"] == "Rite of the Dawn"
        and "radiant" in str(b["subclassFeature"][2])
        and all(z in str(style) for z in ("Archery", "Dueling")),
        "unreviewed blood choice",
    )
    mk = classes[MONSTER]["classFeature"][6]
    pain = classes[KNIGHT]["subclassFeature"][21]
    require(
        mk["name"] == "Expert Strike"
        and "Intelligence modifier" in str(mk["entries"])
        and pain["name"] == "Dispater's Blessing"
        and "heavy armor" in str(pain["entries"])
        and classes[KNIGHT]["optionalfeature"][24]["name"] == "Lies",
        "changed contract",
    )
    boxer = classes[FISTS]
    knuckle = boxer["baseitem"][0]
    require(
        knuckle["name"] == "Brass Knuckles"
        and knuckle["weight"] == 1
        and knuckle["value"] == 100
        and knuckle["weaponCategory"] == "simple"
        and "Simple Melee Weapons" in str(boxer["classFeature"][0])
        and "12 plus" in str(boxer["classFeature"][1])
        and boxer["class"][0]["classTableGroups"][0]["rows"][12][0]["toRoll"]
        == [{"number": 1, "faces": 12}],
        "different punches",
    )
    for k in (BLOOD, MONSTER, MAGUS, RANGER):
        require(
            any(
                t["name"] == "Fighting Style" and t.get("className") == k
                for t in classes[k]["classFeature"]
            ),
            "style not granted",
        )
    for cls in (MONSTER, BLOOD, KNIGHT, FISTS):
        require(
            any(
                t["name"] == "Extra Attack"
                and t.get("className") == cls
                and t["level"] <= 13
                for t in classes[cls]["classFeature"]
            ),
            "wrong attacks",
        )
    for index, n in ((22, "Archery"), (95, "Dueling")):
        feat = read("feats.json", f"/feat/{index}")
        require(
            feat["name"] == n and feat["source"] == "XPHB" and "+2" in str(feat),
            "changed feat",
        )
        witnesses[n] = digest(feat)
    for n, i in ARM.items():
        q = read("items-base.json", f"/baseitem/{i}")
        require(
            q["source"] == "XPHB"
            and q["name"] == n
            and q["dmg1"]
            == "1d" + str(4 if n == "Dagger" else 6 if n == "Javelin" else 8),
            "wrong die",
        )
        witnesses[n] = digest(q)
    for n in (
        "Traveler's Clothes",
        "Breastplate",
        "Plate Armor",
        "Arrows (20)",
        "Quiver",
        "Shield",
        "Component Pouch",
        PACK,
    ):
        witnesses[n] = gear.item(n)["hash"]
    for book, idx in (("aud", 0), ("xmm", 207)):
        t = read(f"bestiary/bestiary-{book}.json", f"/monster/{idx}")
        require(
            t["name"] in ("Abveku", "Glabrezu")
            and "fire" in t["resist"]
            and t["type"]["type"] == "fiend"
            and "radiant" not in t["resist"],
            "resistance",
        )
        witnesses[book] = digest(t)
    witnesses["sheet"] = sha(Path(body.__file__).read_bytes())
    return witnesses, approved


def equip(identity, p):
    a = p.kit.apply().hand
    cls = a.cls
    _facts, values = source()
    require(
        cls in BOUND and not a.gear and not a.wings and p.training == ((cls, 13),),
        "extra items",
    )
    strength = values[cls, p.stats]
    st, dex, con, mental, _, cha = p.stats
    actor = p
    dagger = p.far.name == "Dagger"
    bow = p.far.name == "Longbow"
    shield = cls in (MAGUS, KNIGHT) or cls == BLOOD and dagger
    heavy = identity == "Illrigger/Painkiller/IllriggerRevised"
    armor = ("Plate Armor" if heavy else "Breastplate") if cls != FISTS else ""
    guard_ac = (18 if heavy else 14 + min(2, dex)) + 2 * shield if armor else 12 + con
    require(
        guard_ac == a.armor
        and (not heavy or strength >= 15)
        and (not armor or armor != "Plate Armor" or a.entry.seat.speed == 30),
        "unworn defense " + identity,
    )
    if cls == RANGER:
        require(
            p.close.name == "熟练近战武器" and p.close.faces == 8,
            "unreviewed substitution",
        )
        actor = p._replace(close=p.close._replace(name="Rapier"))
    weapon = actor.close.name
    second = actor.far.name
    near = st if cls in (FISTS, KNIGHT) else dex
    if cls == KNIGHT and p.close.hit == cha + 5:
        near = cha
    accurate = mental if cls == MONSTER else 0
    distant = st if cls in (FISTS, KNIGHT) else dex
    style = 2 if cls == MAGUS or cls == BLOOD and dagger else 0
    require(
        weapon
        in (
            ("Unarmed Strike", "Brass Knuckles")
            if cls == FISTS
            else ("Longsword",)
            if cls == KNIGHT
            else ("Rapier",)
        )
        and second
        in (
            ("Javelin",)
            if cls in (KNIGHT, FISTS)
            else ("Dagger",)
            if cls == MAGUS
            else ("Longbow", "Dagger")
            if cls == BLOOD
            else ("Longbow",)
        )
        and p.attacks
        == (
            1
            if cls == MAGUS or cls == RANGER and "/Hunter Conclave/" not in identity
            else 2
        )
        and p.close[1:]
        == (
            5 + near + accurate,
            near + accurate + style,
            1,
            12 if cls == FISTS else 8,
            5,
            5,
            20,
        )
        and p.far[1:]
        == (
            5 + distant + accurate + 2 * bow,
            distant + accurate,
            1,
            12 if cls == FISTS else 8 if bow else 4 if dagger else 6,
            150 if bow else 20 if dagger else 30,
            600 if bow else 60 if dagger else 120,
            20,
        ),
        "unearned weapon " + identity,
    )
    goods = Counter({PACK: 1, "Traveler's Clothes": 1})
    if armor:
        goods[armor] += 1
    if shield:
        goods["Shield"] += 1
    if p.spells or a.spells:
        goods["Component Pouch"] += 1
    if weapon != "Unarmed Strike":
        goods[weapon] += 1
    if bow:
        goods.update({"Quiver": 2, "Arrows (20)": 2, "Longbow": 1})
    else:
        goods[second] += 6
    cp = weight = 0
    for obj, n in goods.items():
        if obj == "Brass Knuckles":
            price = mass = 100
        else:
            t = gear.item(obj)
            price = t["cp"]
            mass = t["hundredths"]
        cp += n * price
        weight += n * mass
    require(cp <= LIMIT and weight <= strength * 1500, "unfunded selection")
    bag = kit.forge.kits.Pack(
        cls, strength * 1500, weight, LIMIT - cp, *kit.forge.kits.contents(PACK), ()
    )
    return (
        actor,
        bag,
        40 if bow else 6,
        {
            "supply": sorted(goods.items()),
            "strength": strength,
            "ac": guard_ac,
            "capacity": bag.capacity,
            "load": weight,
            "price": cp,
        },
    )


def config(src):
    jobs, opt, boards, cost = kit.forge.base.timing.load(
        [src / n for n in kit.forge.base.tr.NAMES], src / "health", "whole"
    )
    records = []
    deck = []
    for key, hands in jobs:
        if key[1] not in ("base", "subclass"):
            continue
        if hands[0][0].kit.apply().hand.cls in gear.stats():
            continue
        proposed = []
        for h, (p, m) in enumerate(hands):
            info = p.kit.apply().hand
            tag = guard(info.cls)
            n = 0
            row = {}
            if tag == "priced":
                actor, bag, n, row = equip(key[0], p)
                proposed.append((actor, m, bag))
            records.append(
                [list(key), h, info.cls, m, p.close.name, p.far.name, tag, n, row]
            )
        if proposed:
            require(
                len(proposed) == len(hands) and sum(a[1] for a in proposed) == 10**12,
                "partial family",
            )
            deck.append((key, proposed))
    require(len(deck) == 41 and len(records) == 165, "unmatched classes")
    return records, (deck, opt, boards, cost)
