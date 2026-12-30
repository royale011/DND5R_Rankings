"""Bind specific physical equipment at level 13, including bodies that cannot use it."""

import json
from collections import Counter
from functools import lru_cache

from strength.adventure import expedition_stock as stock
from strength.adventure import inputs
from strength.adventure.chain_catalog import read, require
from strength.adventure.fort_cards import Tool
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest
from strength.resources.cold_cards import options

CAREERS = ("Gunslinger", "Expert Sidekick", "Warrior Sidekick", "Spellcaster Sidekick")
TEMPLATES = {
    "Scout": 389,
    "Wolf": 479,
    "Guard": 232,
    "Noble": 321,
    "Priest Acolyte": 355,
}
BOOK = "ValdaGunslinger"
KIT = stock.kit
GEAR = stock.gear
SHELF = (
    ROOT
    / "5etools-homebrew/collection/Mage Hand Press; Valda's Spire of Secrets - Player Pack 2.json"
)
WOLF = "Wolf"
FIRE = "Gunslinger"
STYLES = ("ordinary", "contrast")


@lru_cache(None)
def origins():
    all_items = stock.source()[0]
    docs = {v: all_items[v] for v in CAREERS}
    obj = json.loads((ROOT / docs[FIRE]["file"]).read_text(encoding="utf-8-sig"))
    q = obj["class"][0]
    require(
        q["source"] == BOOK
        and "revolver|valdagunslinger" in str(q["startingEquipment"])
        and "quantity': 50" in str(q["startingEquipment"]),
        "other edition",
    )
    for i, expected in (
        (0, "Fighting Style"),
        (1, "Quick Draw"),
        (7, "Extra Attack"),
        (12, "Critical Shot"),
        (14, "Overkill"),
        (16, "Cheat Death"),
    ):
        c = obj["classFeature"][i]
        require(
            c["name"] == expected and c["source"] == BOOK and c["level"] <= 13,
            "unknown training",
        )
    extra = json.loads(SHELF.read_text(encoding="utf-8-sig"))["subclassFeature"][1]
    require(
        extra["subclassShortName"] == "Pistolero"
        and extra["name"] == "Close-Quarters Shooting"
        and extra["source"] == "ValdaPlayerPack2",
        "incorrect close training",
    )
    docs["close"] = digest(extra)
    firearms = {}
    for i, name in ((2, "Bullet"), (12, "Musket"), (16, "Revolver")):
        v = obj["baseitem"][i]
        require(v["source"] == BOOK and v["name"] == name, "unmatched gear")
        if name != "Bullet":
            hand = name == "Revolver"
            require(
                v["range"] == ("30/120" if hand else "40/120")
                and v["dmg1"] == ("2d6" if hand else "1d12")
                and v["dmgType"] == "P"
                and (
                    (
                        "GC:VSS-F" in v["property"]
                        and "GC:VSS-R" in v["property"]
                        and v["reload"] == 6
                    )
                    if hand
                    else ("LD|XPHB" in v["property"] and "2H|XPHB" in v["property"])
                ),
                "unknown arm",
            )
        firearms[name] = {"cp": v["value"], "hundredths": round(v["weight"] * 100)}
    docs["goods"] = firearms
    docs["cards"] = {}
    for name, idx in TEMPLATES.items():
        b = read("bestiary/bestiary-xmm.json", f"/monster/{idx}")
        require(
            b["name"] == name
            and b["cr"] in ("0", "1/8", "1/4", "1/2")
            and (b.get("languages") or name == WOLF),
            "wrong template",
        )
        docs["cards"][name] = digest(b)
    for i, name in (
        (0, "Bonus Proficiencies"),
        (18, "Bonus Proficiencies"),
        (29, "Bonus Proficiencies"),
        (30, "Martial Role"),
        (35, "Extra Attack"),
        (38, "Improved Defense"),
    ):
        v = read("class/class-sidekick.json", f"/classFeature/{i}")
        require(v["source"] == "TCE" and v["name"] == name, "different sidekick rule")
        docs[str(i)] = digest(v)
    return docs


def cost(name):
    if name in origins()["goods"]:
        return origins()["goods"][name]
    return GEAR.item(name)


def build_bank(jobs):
    bank = {}
    with inputs.full_vocabulary():
        body = __import__("physiology")
        for key, hands in jobs:
            cls = hands[0][0].kit.apply().hand.cls
            raw = Counter()
            allowed = {}
            for mass, (z,) in options(key[0], 13, 0, 0):
                pub = z["publication"]
                w = pub["weapon"]
                if cls == FIRE:
                    label = FIRE
                    role = key[0].split("/")[1] if key[1] != "base" else ""
                    strength = 8
                else:
                    label = pub["chassis"]["template"]
                    role = pub["chassis"]["role"]
                    strength = body.scores(cls, 13, role + "/" + label, 0)[0]
                sig = (
                    tuple(z["stat"]),
                    z["ac"],
                    z["hp"],
                    w[0]["name"],
                    w[1]["name"],
                    w[1]["hit"],
                )
                require(label == FIRE or label in TEMPLATES, "unknown type")
                require(
                    allowed.setdefault(sig, (label, role, strength))
                    == (label, role, strength),
                    "ambiguous role",
                )
                raw[sig] += round(mass * 10**12)
            test = Counter()
            for i, (p, m) in enumerate(hands):
                h = p.kit.apply().hand
                sig = (p.stats, h.armor, h.hp, p.far.name, p.close.name, p.close.hit)
                require(sig in allowed, "incomplete " + key[0])
                test[sig] += m
                bank[key, i] = allowed[sig]
            require(
                raw.keys() == test.keys()
                and sum(abs(raw[s] - test[s]) for s in raw) <= 9
                and sum(test.values()) == 10**12,
                "different distribution",
            )
    return bank


def armor(p, n):
    if n == p.kit.apply().hand.armor:
        return p
    a = p.kit.origin.aid
    return p._replace(
        kit=p.kit._replace(
            origin=p.kit.origin._replace(aid=a._replace(hand=a.hand._replace(armor=n)))
        )
    )


def load(key, p, basis, arm):
    species, role, strength = basis
    hand = p.kit.apply().hand
    cls = hand.cls
    require(
        arm in STYLES
        and not hand.wings
        and not hand.gear
        and p.training == ((cls, 13),)
        and (strength - 10) // 2 == p.stats[0],
        "wrong template or strength " + key[0] + str(basis),
    )
    extra = arm == "contrast"
    warrior = cls == "Warrior Sidekick"
    gear = Counter()
    n = 2 if warrior or species in ("Scout", FIRE) else 1
    st, dex = p.stats[:2]
    attack = 2 if warrior and role == "attacker" else 0
    crit = 19 if warrior else 20
    shield = False
    if species != WOLF:
        gear.update({stock.PACK: 1, "Traveler's Clothes": 1})
        if hand.spells or p.spells:
            gear["Component Pouch"] += 1

    def tool(name, mod, size, low=5, high=5):
        return Tool(name, 5 + mod + attack, mod, 1, size, low, high, crit)

    if species == FIRE:
        # Same class always includes a Revolver option. The venture can
        # instead pay for a Renaissance Musket. Never change shelf mid-day.
        ac = 12 + dex
        gear.update({"Studded Leather Armor": 1, "Bullet": 50, "Dagger": 2, "Pouch": 2})
        gear["Musket" if extra else "Revolver"] += 1
        close = tool("Dagger", dex, 4)
        far = (
            Tool("Musket", 7 + dex, dex, 1, 12, 40, 120, 18)
            if extra
            else Tool("Revolver", 7 + dex, dex, 2, 6, 30, 120, 18)
        )
        capacity = 50
    elif species == "Guard":
        shield = True
        gear["Shield"] = 1
        if warrior:
            require(strength >= 15, "slowed guard")
            ac = 21
            gear.update({"Plate Armor": 1, "Longsword": 1, "Javelin": 6})
            close = tool("Longsword", st, 8)
            far = tool("Javelin", st, 6, 30, 120)
        else:
            gear.update({"Chain Shirt": 1, "Spear": 7})
            ac = 13 + min(2, dex) + 2
            close = tool("Spear", st, 6)
            far = tool("Spear", st, 6, 20, 60)
        capacity = 6
    elif species == "Noble":
        gear.update(
            {
                "Breastplate": 1,
                "Rapier": 1,
                "Light Crossbow": 1,
                "Crossbow Bolt Case": 2,
                "Bolts (20)": 2,
            }
        )
        ac = 14 + min(2, dex)
        close = tool("Rapier", dex, 8)
        far = tool("Light Crossbow", dex, 8, 80, 320)
        capacity = 40
    elif species == "Scout":
        require(dex >= 2, "heavy bow")
        gear.update(
            {
                "Studded Leather Armor": 1,
                "Shortsword": 1,
                "Longbow": 1,
                "Quiver": 2,
                "Arrows (20)": 2,
            }
        )
        ac = 12 + dex
        close = tool("Shortsword", dex, 6)
        far = tool("Longbow", dex, 8, 150, 600)
        capacity = 40
    elif species == "Priest Acolyte":
        gear.update({"Chain Shirt": 1, "Mace": 1, "Amulet": 1})
        ac = 13 + min(2, dex)
        close = tool("Mace", st, 6)
        far = Tool("Radiant Flame", 5 + p.stats[4], 0, 2, 6, 60, 60, 20)
        capacity = 0
    else:
        require(
            species == WOLF and warrior and role in ("attacker", "defender"),
            "unknown species",
        )
        # Follow the assigned natural weapon in the archived template. Also
        # test Strength because the base wolf has equal printed modifiers.
        ac = 13
        close = tool("Bite", st if extra else dex, 6)
        far = None
        capacity = 0
    require(
        n == p.attacks
        and (hand.armor == ac or species == "Noble" and hand.armor == 15 and ac == 16),
        "unverified AC",
    )
    equipment = sorted(gear.items())
    mass = sum(cost(k)["hundredths"] * q for k, q in equipment)
    price = sum(cost(k)["cp"] * q for k, q in equipment)
    require(
        mass <= strength * 1500
        and price <= stock.LIMIT
        and (not shield or far.name in ("Spear", "Javelin")),
        "unfunded shipment",
    )
    camp = KIT.forge.kits.contents(stock.PACK) if gear else (0, 0, 0)
    pack = KIT.forge.kits.Pack(
        cls, strength * 1500, mass, stock.LIMIT - price if gear else 0, *camp, ()
    )
    fixed = armor(p, ac)._replace(close=close, far=far)
    require(fixed.kit.apply().hand.armor == ac, "unequipped")
    return (
        fixed,
        pack,
        {
            "body": species,
            "role": role,
            "AC": ac,
            "old": hand.armor,
            "strength": strength,
            "price": price,
            "load": mass,
            "shield": int(shield),
            "goods": equipment,
            "ammo": capacity,
            "near": list(close),
            "far": list(far) if far else None,
            "speed": hand.entry.seat.speed,
        },
    )


def config(src):
    jobs, opt, panels, costs = KIT.forge.base.timing.load(
        [src / n for n in KIT.forge.base.tr.NAMES], src / "health", "whole"
    )
    selected = [
        (k, h)
        for k, h in jobs
        if h[0][0].kit.apply().hand.cls in CAREERS and k[1] in ("base", "subclass")
    ]
    bank = build_bank(selected)
    require(len(bank) == 24 and len(selected) == 11, "missing role")
    data = []
    cfg = {}
    for variant in STYLES:
        deck = []
        for ix, (key, hands) in enumerate(selected):
            seats = []
            for index, (p, m) in enumerate(hands):
                tweaked, bag, info = load(key, p, bank[key, index], variant)
                seats.append((tweaked, m, bag))
                data.append([ix, index, list(key), variant, m, info])
            deck.append((key, seats))
        cfg[variant] = (deck, opt, panels, costs)
    return data, cfg
