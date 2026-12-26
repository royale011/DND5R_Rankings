"""Conditional L13 party kits, with the paid manuscript rather than a class-name surrogate."""

from collections import Counter
from functools import lru_cache

from strength.adventure import roles_loadout as roles
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest
from strength.build_scope import admitted
from strength.damage import named_cards as manuscripts
from strength.function.named_loadout import literary

if __package__:
    from . import volunteer_packs as kits
else:
    import volunteer_packs as kits

PLATFORM = "魔法装备武器平台"
WARDEN = "形态防御游击"
SHIELDS = {"Dora 探险支援", "塔拉什克侦探", PLATFORM, WARDEN}
BUDGET = 525000


def build(base, key, h):
    name, role, var = key
    require(role == "build" and (name, var) in admitted(), "outside named selection")
    c = manuscripts.card(base / "hands" / "cards", name, 13, var)
    short = name.split("：")[-1]
    profile = literary(c)
    sheet = h.kit.apply().hand
    require(
        c["first_class"] == sheet.cls
        and c["modifiers"]["str"] == h.stats[0]
        and c["levels"] == dict(h.training),
        "not this growth",
    )
    require(
        sheet.armor == profile["ac"]
        and c["weapons"] == {"near": h.close.name, "far": h.far.name},
        "different weapon or armor",
    )
    # For an unspecified expedition, leave unused starting equipment in
    # storage. Do not sell it or assume an additional award of magic items.
    suit = {
        "Half Plate": "Half Plate Armor",
        "Studded Leather": "Studded Leather Armor",
    }.get(profile["armor"], profile["armor"])
    inventory = Counter(
        {
            "Traveler's Clothes": 1,
            "Backpack": 1,
            suit: 1,
            h.close.name: 1,
            h.far.name: 1,
        }
    )
    inventory.update(profile["tool_training"])
    if short in SHIELDS:
        inventory["Shield"] = 1
    if "Wizard" in c["levels"]:
        inventory["Spellbook"] = 1
    if set(c["levels"]) - {"Fighter", "Artificer", "Rogue", "Monk"}:
        inventory["Component Pouch"] = 1
    if h.far.name in ("Longbow", "Shortbow"):
        inventory.update({"Quiver": 1, "Arrows (20)": 1})
    elif h.far.name == "Pistol":
        inventory.update({"Pouch": 1, "Firearm Bullets (10)": 2})
    elif h.far.name == "Light Crossbow":
        inventory.update({"Crossbow Bolt Case": 1, "Bolts (20)": 1})
    if name == roles.EXPERT:
        ordinary = kits.gear.kit("Fighter", 13)
        del inventory["Backpack"]  # inside the Dungeoneer’s Pack
        for item, n, _ in ordinary["items"]:
            inventory[item] = max(n, inventory[item])
        inventory["Component Pouch"] = 1
    if short == WARDEN:
        inventory["Healer's Kit"] = 1
    if short == "技能控制混合":
        inventory["Dagger"] = 2
        inventory["Wand"] = 1
    if short == PLATFORM:
        require(
            "Repeating Shot (hand crossbow)" in sheet.gear
            and "Ring of Spell Refueling" in sheet.gear,
            "check artificer plan",
        )
    unknown = ("ring",) if short == PLATFORM else ()
    # Price a standard physical shell for created arms, never buy a modifier.
    mass = sum(kits.gear.item(k)["hundredths"] * n for k, n in inventory.items())
    price = sum((kits.gear.item(k)["cp"] or 0) * n for k, n in inventory.items())
    require(price <= BUDGET and mass <= 1500 * c["stats"]["str"], "unfunded route")
    supplies = kits.contents("Dungeoneer's Pack") if name == roles.EXPERT else (0, 0, 0)
    pack = kits.Pack(
        sheet.cls, 1500 * c["stats"]["str"], mass, BUDGET - price, *supplies, unknown
    )
    return pack, {
        "identity": name,
        "variant": var,
        "signature": digest(c),
        "ability": c["stats"]["str"],
        "armor": sheet.armor,
        "shield": int(short in SHIELDS),
        "near": h.close.name,
        "far": h.far.name,
        "load100": mass,
        "cp": price,
        "oldStrength": kits.gear.kit(sheet.cls, 13)["strength"],
        "oldLoad100": kits.gear.kit(sheet.cls, 13)["load100"],
        "objects": "|".join(f"{k} x{n}" for k, n in sorted(inventory.items())),
    }


def attach(src, jobs):
    rows = []
    active = {}
    for k, hands in jobs:
        if k[1] == "build":
            require(len(hands) == 1, "multiple hands for a fixed route")
            pack, detail = build(src, k, hands[0][0])
            active[k] = pack
            rows.append(detail)
    require(len(active) == 10 and len({k[0] for k in active}) == 9, "named roster")
    return active, rows


@lru_cache(None)
def single(name, h):
    if name == "Bard/College of Valor/XPHB":
        b = kits.standard("Bard", h.stats, 12 + h.stats[1], ())
        require(h.kit.apply().hand.armor == 18 and h.stats[1] == 2, "bard equipment")
        armor = kits.gear.item("Breastplate")
        shield = kits.gear.item("Shield")
        return b._replace(
            load=b.load
            - kits.gear.item("Studded Leather Armor")["hundredths"]
            + armor["hundredths"]
            + shield["hundredths"],
            price=b.price - armor["cp"] - shield["cp"],
        )
    if name == "Fighter/Psi Warrior/XPHB":
        b = kits.gear.kit("Fighter", 13)
        require(
            tuple((i - 10) // 2 for i in b["stats"][:3]) == h.stats[:3]
            and b["strength"] == 10,
            "changed physical stats",
        )
        return kits.standard(
            "Fighter",
            tuple((i - 10) // 2 for i in b["stats"]),
            h.kit.apply().hand.armor,
            (),
        )
    return kits.kit(h)
