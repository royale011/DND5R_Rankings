"""Source-bound mundane kits; decisions precede knowledge of the rooms or dice."""

import ast
import json
from collections import Counter
from fractions import Fraction as F
from functools import cache

from . import expedition_supply as supply
from . import life_after
from .decision_trials import table
from .field_profiles import inputs, require, stamp
from .live_pilot import ROOT, sha
from .validation import digest

BOOK = ROOT / "5etools-src/data"
BASE = ROOT / "docs/work-notes/base-class-trial/cards.py"
# The project controls have no class, feats, magic or spell list. Their actual
# assignments, unlike their displayed modifiers, need a concrete strength.
HELPERS = {
    "Ref": (12, 14, 14, 14, 14, 14),
    "Guard": (16, 14, 16, 10, 12, 10),
    "Guide": (12, 16, 14, 12, 14, 10),
}
LEVELS = tuple(range(1, 21))
KIT = {
    "Ref": [
        "Scale Mail",
        "Spear",
        "Dagger",
        "Shortbow",
        "Arrows (20)",
        "Quiver",
        "Explorer's Pack",
    ],
    "Guard": ["Scale Mail", "Longsword", "Dagger", "Explorer's Pack"],
    "Guide": [
        "Studded Leather Armor",
        "Dagger",
        "Shortbow",
        "Arrows (20)",
        "Quiver",
        "Thieves' Tools",
        "Explorer's Pack",
    ],
}
ROLES = ("wizard", "cleric", "warlock", "rogue")
MASS = (145, 150, 140, 125)
ARMS = ("travel", "cache", "scale")
POUCH = "Component Pouch"


@cache
def stats():
    # Parse the existing data literal, not the old trial module's executable
    # imports (which populate a different release's cache).
    src = BASE.read_bytes()
    require(
        sha(src) == "421083ac7037dcdd1dcb91a777c2de34bde322981226f25a640647c880ee846f",
        "revisit growth and inventory",
    )
    st = next(
        ast.literal_eval(a.value)
        for a in ast.parse(src).body
        if isinstance(a, ast.Assign)
        and isinstance(a.targets[0], ast.Name)
        and a.targets[0].id == "STATS"
    )
    for c in ("Bard", "Sorcerer", "Warlock"):
        st[c] = (
            (8, 14, 14, 10, 12, 17),
            {4: (5, 2), 8: (5, 5), 12: (2, 2), 16: (2, 2), 19: (2,)},
        )
    return st


def attributes(cls, level, feat_at=0):
    require(type(level) is int and level in LEVELS, "bad level")
    if cls in HELPERS:
        return HELPERS[cls]
    base, changes = stats()[cls]
    values = list(base)
    for lv, indices in changes.items():
        if lv <= level:
            if lv == feat_at:
                main = {
                    "Paladin": 5,
                    "Artificer": 3,
                    "Druid": 4,
                    "Cleric": 4,
                    "Ranger": 4,
                    "Bard": 5,
                    "Wizard": 3,
                    "Warlock": 5,
                    "Sorcerer": 5,
                }
                indices = (main[cls],)
            for i in indices:
                values[i] = min(24 if lv == 20 else 20, values[i] + 1)
    return tuple(values)


@cache
def read(name):
    return json.loads((BOOK / name).read_bytes())


@cache
def catalog():
    life_after.grapple_sources()
    pins, start = supply.evidence()
    costs = supply.catalog()["prices"]
    goods = {}
    for file, key in [("items-base.json", "baseitem"), ("items.json", "item")]:
        for i, r in enumerate(read(file)[key]):
            if r["source"] != "XPHB":
                continue
            name = r["name"]
            lb = r.get("weight")
            if name in supply.PACKS:
                lb = costs[name]["lb"]
            if name == "Sprig of Mistletoe":
                lb = 0
            if lb is None or "value" not in r:
                continue
            goods[name.lower()] = {
                "name": name,
                "hundredths": int(F(str(lb)) * 100),
                "cp": r["value"],
                "kind": r.get("type", "").split("|")[0],
                "ac": r.get("ac"),
                "strength": r.get("strength", 0),
                "ref": "5etools-src/data/" + file + "#/" + key + "/" + str(i),
                "hash": digest(r),
            }
    wizard = read("class/class-wizard.json")["classFeature"][16]
    require(
        "weighs 3 pounds" in str(wizard) and wizard["source"] == "XPHB",
        "spellbook weight",
    )
    goods["spellbook"] = {
        "name": "Spellbook",
        "hundredths": 300,
        "kind": "",
        "ac": None,
        "strength": 0,
        "cp": None,
        "ref": "5etools-src/data/class/class-wizard.json#/classFeature/16",
        "hash": digest(wizard),
    }
    armor = read("spells/spells-xphb.json")["spell"][216]
    require(
        armor["name"] == "Mage Armor"
        and armor["level"] == 1
        and armor["duration"][0]["duration"] == {"type": "hour", "amount": 8}
        and "13 plus" in str(armor["entries"]),
        "Mage Armor",
    )
    defense = read("feats.json")["feat"][82]
    require(
        defense["source"] == "XPHB"
        and defense["name"] == "Defense"
        and "+1" in str(defense["entries"]),
        "defense style",
    )
    book = read("book/book-xphb.json")["bookData"][0]["data"]
    require("fifty coins weigh a pound" in str(book[6]), "coin weight")
    higher = start["higher"]["entries"][2]["rows"]
    require(
        [r[0] for r in higher] == ["2–4", "5–10", "11–16", "17–20"]
        and all(
            s in r[1]
            for s, r in zip(["500", "5,000", "20,000"], higher[1:], strict=True)
        ),
        "higher-level starting budget",
    )
    return goods, pins, start


def item(name):
    return catalog()[0][name.lower()]


def kit(cls, level, mode="travel", *, higher=True, feat_at=0):
    require(mode in ARMS and type(higher) is bool, "unregistered pack")
    scores = attributes(cls, level, feat_at)
    strength, dex, con, _, wis, _ = scores
    _goods, pins, start = catalog()
    inventory = Counter()
    stored = Counter()
    purchases = []
    budget = (
        (0, 52500, 525000, 2025000)[sum(level >= k for k in (5, 11, 17))]
        if higher
        else 0
    )
    if cls in HELPERS:
        origin = "project:mundane-125gp"
        credit = 12500
        training = {
            "Guide": ["light"],
            "Guard": ["medium", "shield"],
            "Ref": ["medium"],
        }[cls]
        for name in KIT[cls]:
            credit -= item(name)["cp"]
            inventory[name] += 1
        require(credit >= 0, "control overspent")
    else:
        choice = "B" if cls == "Fighter" else "A"
        file, ptr, _proof = pins[cls]
        origin = file + "#" + ptr + "/" + choice
        training = read(file)["class"][1]["startingProficiencies"].get("armor", [])
        require(read(file)["class"][1]["name"] == cls, "different starter class")
        credit = 0
        for row in start[cls]["defaultData"][0][choice]:
            if "value" in row:
                credit += row["value"]
                continue
            if "item" in row:
                name = row["item"].split("|")[0]
                name = {"holy symbol": "amulet", "druidic focus": "quarterstaff"}.get(
                    name, name
                )
            elif row.get("special") == "Spellbook":
                name = "Spellbook"
            else:
                require(
                    "instrumentMusical"
                    in row.get("equipmentTypes", [row.get("equipmentType")]),
                    "unfixed equipment choice",
                )
                name = "Flute"
            inventory[item(name)["name"]] += row.get("quantity", 1)
    original = credit
    credit += budget

    def buy(name, replace=None):
        nonlocal credit
        price = item(name)["cp"]
        require(price is not None and price <= credit, "unfunded " + name)
        if replace:
            require(inventory[replace] == 1, "not owned")
            inventory[replace] -= 1
            stored[replace] += 1
        credit -= price
        purchases.append([name, price, replace])
        inventory[name] += 1

    if cls != "Wizard":
        buy("Traveler's Clothes")
    if cls == "Guard" and level >= 5 and credit >= 1000:
        buy("Shield")
    if budget:
        if cls in ("Rogue", "Bard", "Warlock"):
            buy("Studded Leather Armor", "Leather Armor")
        if cls in ("Guard", "Ref") and mode != "scale":
            buy("Breastplate", "Scale Mail")
        if cls == "Cleric":
            buy("Breastplate" if mode != "scale" else "Scale Mail", "Chain Shirt")
        if cls == "Paladin":
            buy("Plate Armor" if level >= 11 else "Splint Armor", "Chain Mail")
        if cls == "Artificer":
            buy("Shield")
            buy(
                "Breastplate" if mode != "scale" else "Scale Mail",
                "Studded Leather Armor",
            )
        if cls == "Barbarian" and 10 + (dex - 10) // 2 + (con - 10) // 2 < 14 + min(
            2, (dex - 10) // 2
        ):
            buy("Breastplate" if mode != "scale" else "Scale Mail")
        if cls in ("Warlock", "Wizard", "Sorcerer"):
            buy(POUCH)
    if mode == "cache":
        for name in supply.PACKS:
            if inventory[name]:
                stored[name] += inventory.pop(name)
    # A budget is a permitted purchase ceiling, not an automatic pile of
    # thousands of coins. Only the unspent starting purse travels here.
    coins = min(credit, original) if budget else credit
    require(coins % 100 == 0, "unresolved coin denomination")
    counted = coins // 100
    entries = []
    armor = None
    for name, count in sorted(inventory.items()):
        if not count:
            continue
        obj = item(name)
        if obj["kind"] in ("LA", "MA", "HA"):
            require(
                armor is None
                and {"LA": "light", "MA": "medium", "HA": "heavy"}[obj["kind"]]
                in training
                and strength >= int(obj["strength"]),
                "unsupported armor",
            )
            armor = name
        entries.append([name, count, obj["hundredths"] * count])
    shield = bool(inventory["Shield"])
    require(not shield or "shield" in training, "no shield training")
    dm = (dex - 10) // 2
    defense = 10 + dm
    if armor:
        obj = item(armor)
        defense = obj["ac"] + {"LA": dm, "MA": min(2, dm), "HA": 0}[obj["kind"]]
    elif cls == "Monk":
        defense += (wis - 10) // 2
    elif cls == "Barbarian":
        defense += (con - 10) // 2
    style = int(cls == "Paladin" and level >= 2 and bool(armor))
    defense += style + 2 * shield
    hundredths = sum(t[2] for t in entries) + 2 * counted
    return {
        "cls": cls,
        "level": level,
        "origin": origin,
        "mode": mode,
        "training": training,
        "strength": strength,
        "stats": list(scores),
        "armor": armor,
        "shield": shield,
        "defenseStyle": style,
        "baseAC": defense,
        "items": entries,
        "stored": dict(stored),
        "openingCp": original,
        "extraCp": budget,
        "spent": purchases,
        "coins": counted,
        "unissuedCp": credit - coins,
        "load100": hundredths,
        "normal100": strength * 1500,
    }


def party(who, mode):
    result = {}
    for n, (seat, name) in enumerate(
        zip(ROLES, ("Wizard", who, "Warlock", "Rogue"), strict=True)
    ):
        record = kit(name, 17, mode)
        require(record["load100"] <= record["normal100"], "over capacity before pickup")
        child = []
        for obj, count, total in record["items"]:
            for i in range(count):
                held = bool(
                    obj == "Shield" or (seat == "rogue" and obj == "Dagger" and i == 0)
                )
                label = (
                    "knife"
                    if held and obj == "Dagger"
                    else seat + "-" + str(len(child))
                )
                child.append(
                    {
                        "id": label,
                        "name": obj,
                        "held": held,
                        "hundredths": total // count,
                    }
                )
        result[seat] = dict(record, inventory=child, body=MASS[n])
    return result


@cache
def item_weights():
    # Items with no printed mass remain unknown. They are not weightless.
    names = {
        "jug": "Alchemy Jug",
        "stones": "Sending Stones",
        "ring": "Ring of Protection",
        "soft": "Boots of Elvenkind",
        "gloves": "Gloves of Thievery",
        "web": "Wand of Web",
        "wings": "Winged Boots",
        "brazier": "Brazier of Commanding Fire Elementals",
        "censer": "Censer of Controlling Air Elementals",
        "cube": "Cube of Force",
        "pearl": "Pearl of Power",
        "helm": "Helm of Teleportation",
        "airgem": "Elemental Gem, Blue Sapphire",
        "earthgem": "Elemental Gem, Yellow Diamond",
        "watergem": "Elemental Gem, Emerald",
        "firegem": "Elemental Gem, Red Corundum",
        "refund": "Spell-Refueling Ring",
    }
    result = {}
    for tag, n in names.items():
        found = [
            (i, r)
            for i, r in enumerate(read("items.json")["item"])
            if r["name"] == n and r["source"] in ("XDMG", "EFA")
        ]
        require(len(found) == 1, "unresolved magic source " + n)
        i, r = found[0]
        result[tag] = [n, r["source"], i, r.get("weight"), digest(r)]
    return result


def sheet_report():
    out = [
        [
            "role",
            "level",
            "kit",
            "carriedLb",
            "maxLb",
            "worn",
            "shield",
            "beforeMagic",
            "projectedAC",
            "cards",
            "matchingAttributes",
            "magicOnCard",
            "status",
        ]
    ]
    proof = {}
    variants = [
        [
            "role",
            "level",
            "family",
            "choice",
            "hash",
            "build",
            "strength",
            "carryLb",
            "ordinaryLb",
            "knownMinimumLb",
            "unweighedItems",
            "beforeSpellsAC",
            "oldAC",
            "preparedArmor",
            "spendLevel",
            "withPaidArmorAC",
            "activation",
            "familyWeight",
        ]
    ]
    from collections import defaultdict
    from dataclasses import replace

    growth = defaultdict(list)
    # Rebuild the original choices through the very same annotation pipeline.
    # Identical projected cards can pool different prior ASIs. Use the full
    # profile to join them, retain each alternative with its own share.
    with inputs.full_vocabulary() as modules:
        forms = modules[2]
        annotate, normalize = modules[4:6]
        for key in ["Ref", *stats()]:
            for level_ in LEVELS:
                for w, card in forms.inputs.variants_of(key, level_):
                    actual = replace(
                        card, window=forms.WINDOWS[0], stock=forms.PRIMARY[0]
                    )
                    raw = normalize(annotate(forms.inputs.profile(actual), 0), "on")
                    growth[key, level_, stamp(raw)].append(
                        (w, card.variant, card.feat_at)
                    )
    for cls in [*HELPERS, *stats()]:
        for level in LEVELS:
            b = kit(cls, level)
            if cls in ("Guard", "Guide"):
                expected = (18 if level >= 5 else 16) if cls == "Guard" else 15
                rows = []
                matches = 0
                magic = 0
            else:
                packet = inputs.produce(cls, level)
                proof[f"{cls}/{level}"] = stamp(packet)
                rows = [a for f in packet["profiles"] for a in f["alternatives"]]
                expected = rows[0]["ac"]
                for f, family in enumerate(packet["profiles"]):
                    require(
                        len(family["alternatives"]) == 1,
                        "unreviewed conditional choices",
                    )
                    for j, body in enumerate(family["alternatives"]):
                        options = growth.pop((cls, level, stamp(body)))
                        require(
                            abs(family["weight"] - sum(z[0] for z in options)) < 1e-10,
                            "unmatched grouping",
                        )
                        for w, label, feat in options:
                            branch = kit(cls, level, feat_at=feat)
                            require(
                                body["stat"] == [(a - 10) // 2 for a in branch["stats"]]
                                and bool(feat) == body["evocation"],
                                "growth drift",
                            )
                            lower = branch["load100"]
                            unknown = []
                            for tag in body["gear"]:
                                if cls != "Artificer":
                                    raise ValueError("unexpected item source")
                                _name, _source, _ix, mass, _sign = item_weights()[tag]
                                if mass is None:
                                    unknown.append(tag)
                                else:
                                    lower += round(100 * mass)
                            armor = "Mage Armor" in body["known"]
                            active = (
                                armor
                                and bool(body["slots"])
                                and body["slots"][0] > 0
                                and not branch["armor"]
                                and cls in ("Wizard", "Sorcerer")
                            )
                            paid = branch["baseAC"] + 3 * active
                            flags = []
                            if active:
                                flags.append("needs-payment")
                            if paid != body["ac"]:
                                flags.append("armor-or-feature-gap")
                            if unknown:
                                flags.append("unknown-weight")
                            if lower > branch["normal100"]:
                                flags.append("too-heavy")
                            variants.append(
                                [
                                    cls,
                                    level,
                                    f,
                                    j,
                                    stamp(body),
                                    label,
                                    branch["strength"],
                                    branch["normal100"] / 100,
                                    branch["load100"] / 100,
                                    lower / 100,
                                    ",".join(unknown),
                                    branch["baseAC"],
                                    body["ac"],
                                    int(armor),
                                    int(active),
                                    paid,
                                    "+".join(flags) or "mundane",
                                    w,
                                ]
                            )
                matches = sum(
                    r["stat"] == [(s - 10) // 2 for s in b["stats"]] for r in rows
                )
                magic = sum(bool(r["gear"]) for r in rows)
            status = []
            if b["load100"] > b["normal100"]:
                status.append("overload")
            if b["baseAC"] != expected:
                status.append("ac-proof-needed")
            if magic:
                status.append("magic-weight-needed")
            if len(rows) != matches:
                status.append("branch-specific")
            out.append(
                [
                    cls,
                    level,
                    b["origin"],
                    b["load100"] / 100,
                    b["normal100"] / 100,
                    b["armor"],
                    int(b["shield"]),
                    b["baseAC"],
                    expected,
                    len(rows),
                    matches,
                    magic,
                    "+".join(status) or "mundane",
                ]
            )
    require(not growth, "unaccounted growth")
    return table(out), proof, table(variants)
