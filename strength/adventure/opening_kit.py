"""Price actual L13 opening kits before the first roll. The named profiles stay fixed."""

from collections import Counter
from contextlib import contextmanager
from functools import lru_cache
from unittest.mock import patch

from strength.adventure.chain_catalog import read, require
from strength.adventure.validation import digest

if __package__:
    from . import forge_defense as forge
else:
    import forge_defense as forge

gear = forge.kits.gear
ROLE = forge.files.crew.roles_loadout
PLATE = {
    "Cleric/Forge Domain/XGE": 128,
    "Cleric/Order Domain/TCE": 102,
    "Cleric/Nature Domain/PHB": 33,
    "Cleric/Twilight Domain/TCE": 118,
}
DANCE = "Bard/College of Dance/XPHB"
SCALES = "Sorcerer/Draconic Sorcery/XPHB"
ARMORER = "Artificer/Armorer/EFA"
HEXBLADE = "Warlock/The Hexblade/XGE"
WEIGHT = {"Fighter": 10, "Monk": 8, "Ranger": 10, "Rogue": 8, "Wizard": 8}
REST = (
    "Backpack",
    "Rope",
    "Rations",
    "Rations",
    "Waterskin",
    "Tinderbox",
    "Torch",
    "Torch",
    "Oil",
)


@lru_cache(None)
def sources():
    data = forge.sources().copy()

    def require_words(cls, idx, src, *keywords):
        addr = f"class/class-{cls}.json"
        pos = f"/subclassFeature/{idx}"
        obj = read(addr, pos)
        require(
            obj["source"] == src
            and all(q.lower() in str(obj["entries"]).lower() for q in keywords),
            "verify defense " + str(idx),
        )
        data[addr + "#" + pos] = digest(obj)

    for tag, num in PLATE.items():
        require_words("cleric", num, tag.split("/")[-1], "heavy armor")
    require_words("bard", 60, "XPHB", "aren't wearing armor", "shield")
    require_words("bard", 61, "XPHB", "Dexterity and Charisma")
    require_words(
        "sorcerer", 94, "XPHB", "Dexterity and Charisma", "aren't wearing armor"
    )
    require_words("warlock", 46, "XGE", "medium armor", "shields")
    require_words("artificer", 7, "EFA", "Smith's Tools", "No Strength Requirement")
    require_words("artificer", 14, "EFA", "Heavy armor")
    require_words("artificer", 16, "EFA", "additional item", "Armor category")
    ps = read("class/class-artificer.json", "/classFeature/2")
    extra = read("magicvariants.json", "/magicvariant/3")
    require(
        ps["name"] == "Replicate Magic Item"
        and ps["source"] == "EFA"
        and "Tinker's Tools" in str(ps)
        and any(
            "Level 6+" in z.get("caption", "") and "+1 Armor" in str(z["rows"])
            for z in ps["entries"][1]["entries"]
            if isinstance(z, dict) and "rows" in z
        )
        and extra["name"] == "+1 Armor"
        and extra["inherits"]["source"] == "XDMG"
        and extra["inherits"]["bonusAc"] == "+1"
        and {"type": "HA|XPHB"} in extra["requires"],
        "extra formula",
    )
    requirement = read(
        "book/book-xphb.json", "/bookData/0/data/6/entries/4/entries/3/items/0/entry"
    )
    require(
        "10 feet" in requirement and "Strength column" in requirement, "armor speed"
    )
    data.update(armor=digest(extra), plans=digest(ps), speed=digest(requirement))
    for name in (
        "Plate Armor",
        "Breastplate",
        "Studded Leather Armor",
        "Shield",
        "Smith's Tools",
        "Tinker's Tools",
        "Dungeoneer's Pack",
        *REST,
    ):
        data[name] = gear.item(name)["hash"]
    return data


def projection(k, h):
    try:
        old = forge.files.crew.named.single(k[0], h)
        return old, ""
    except KeyError as e:
        require(
            h.kit.apply().hand.cls not in gear.stats()
            and e.args == (h.kit.apply().hand.cls,),
            "unrecognized gear key",
        )
        return None, "unlisted-class"
    except ValueError as e:
        message = str(e)
        require(
            message == "unpriced ASI" or message.startswith("unfunded armor "),
            "unexpected price failure",
        )
        return None, "growth" if message == "unpriced ASI" else "defense"


def adjusted(h, speed):
    aid = h.kit.origin.aid
    a = aid.hand
    entry = a.entry._replace(seat=a.entry.seat._replace(speed=speed))
    changed = aid._replace(hand=a._replace(entry=entry))
    return h._replace(kit=h.kit._replace(origin=h.kit.origin._replace(aid=changed)))


def repack(k, hero, reason, light=False):
    name = k[0]
    card = hero
    actor = hero.kit.apply().hand
    cls = actor.cls
    dex = hero.stats[1]
    stats = hero.stats
    speed = actor.entry.seat.speed
    new_speed = speed
    standard = gear.kit(cls, 13)
    require(
        standard["strength"] == gear.stats()[cls][0][0]
        and (standard["strength"] - 10) // 2 == stats[0],
        "changed strength",
    )
    # Verify the unaltered carrying stat. In these routes no level increase
    # through L13 changes STR, and a change to a mental stat cannot fund it.
    require(
        not any(0 in ix for level, ix in gear.stats()[cls][1].items() if level <= 13),
        "unreviewed strength growth",
    )
    load = standard["load100"]
    price = standard["unissuedCp"]
    suit = standard["armor"]
    worn = suit
    bonus = 0
    shield = standard["shield"]
    armament = Counter({n: c for n, c, _ in standard["items"]})
    unknown = []
    notes = []
    if name == forge.MAPPED[0]:
        card = forge.value(hero, "resist")
        require(not suit and not shield, "unearned training")
        defense = 13 + dex
        notes.append("mage-armor-paid-once")
    elif name in PLATE:
        require(suit == "Breastplate" and shield and speed == 30, "different cleric")
        worn = "Plate Armor" if not light else suit
        plan = gear.item(worn)
        if not light:
            load += plan["hundredths"] - gear.item(suit)["hundredths"]
            price -= plan["cp"]
            new_speed -= 10 * int(standard["strength"] < int(plan["strength"]))
        if name == "Cleric/Forge Domain/XGE":
            bonus = 1 + int(not light)
            notes.append("blessing-on-own-suit")
        defense = plan["ac"] + (min(2, dex) if light else 0) + 2 + bonus
        card = adjusted(hero, new_speed)
        if light:
            a = card.kit.origin.aid
            card = card._replace(
                kit=card.kit._replace(
                    origin=card.kit.origin._replace(
                        aid=a._replace(hand=a.hand._replace(armor=defense))
                    )
                )
            )
    elif name == DANCE or name == SCALES:
        require(not shield, "invalid shield")
        if suit:
            require(
                suit == "Studded Leather Armor" and name == DANCE, "unexpected armor"
            )
            load -= gear.item(suit)["hundredths"]
            worn = None
        defense = 10 + dex + stats[5]
        notes.append("no-spell")
    elif name == HEXBLADE:
        require(suit == "Studded Leather Armor" and not shield, "wrong original")
        worn = "Breastplate"
        shield = True
        price -= gear.item(worn)["cp"] + gear.item("Shield")["cp"]
        load += (
            gear.item(worn)["hundredths"]
            + gear.item("Shield")["hundredths"]
            - gear.item(suit)["hundredths"]
        )
        defense = gear.item(worn)["ac"] + min(2, dex) + 2
    elif name == ARMORER:
        require(
            suit == "Breastplate"
            and shield
            and armament["Tinker's Tools"]
            and armament["Dungeoneer's Pack"],
            "unbound armorer",
        )
        worn = "Plate Armor"
        # The additional plan and creation are dedicated to this suit. No
        # credit for buying the stored breastplate back, no duplicate armor.
        price -= gear.item("Smith's Tools")["cp"]
        load += gear.item(worn)["hundredths"] - gear.item(suit)["hundredths"]
        load += (
            sum(gear.item(x)["hundredths"] for x in REST)
            - gear.item("Dungeoneer's Pack")["hundredths"]
        )
        require(
            forge.kits.contents("Dungeoneer's Pack") == (1, 1, 10), "different pack"
        )
        bonus = 1
        defense = gear.item(worn)["ac"] + bonus + 2
        notes.extend(
            ("extra-plan-+1-plate", "tools-at-departure", "arcane-armor", "light-pack")
        )
    elif reason == "growth":
        require(WEIGHT.get(cls) == standard["strength"], "unbound class or ability")
        if cls == "Wizard":
            require(suit is None and forge.MAGIC in hero.spells, "missing spell")
            defense = 13 + dex
        elif cls == "Monk":
            require(not suit and not shield, "armored monk")
            defense = 10 + dex + stats[4]
        else:
            require(suit == "Studded Leather Armor" and not shield, "unexpected suit")
            defense = 12 + dex
        notes.append("same-physical-kit")
    else:
        raise ValueError(("unpriced", k))
    for obj in actor.gear:
        weight = forge.kits.audit()[obj][3]
        if weight is None:
            unknown.append(obj)
        else:
            load += round(100 * weight)
    require(
        defense == card.kit.apply().hand.armor
        and new_speed == card.kit.apply().hand.entry.seat.speed
        and price >= 0
        and 0
        < load
        <= standard["normal100"]
        + (900 if name == ARMORER else 0),  # food and water allocated before departure
        "unsupported replacement " + str((k, defense, actor.armor, load)),
    )
    pack = next(n for n in armament if n in gear.supply.PACKS)
    counts = (1, 1, 2) if name == ARMORER else forge.kits.contents(pack)
    revised = forge.kits.Pack(
        cls, standard["normal100"], load, price, *counts, tuple(unknown)
    )
    return (
        card,
        revised,
        {
            "suit": worn or "none",
            "shield": int(shield),
            "extra": bonus,
            "work": " ".join(notes),
            "speed": new_speed,
        },
    )


@contextmanager
def charges():
    routine = forge.kits.prepaid

    def equip(p, slot, pos, entry=None):
        if (
            entry is not None
            and entry.school == "Draconic"
            and entry.training == (("Sorcerer", 13),)
        ):
            forge.kits.ORIGINAL(p, slot, pos, entry)
            require(
                p.ac == 10 + entry.stats[1] + entry.stats[5] and not p.used,
                "draconic spell charge",
            )
            return
        return routine(p, slot, pos, entry)

    with patch.object(forge.kits, "prepaid", equip):
        yield


def deck(src, light=False):
    sources()
    jobs, opt, boards, cost = forge.base.timing.load(
        [src / n for n in forge.base.tr.NAMES], src / "health", "whole"
    )
    fixed, _ = forge.files.crew.named.attach(src, jobs)
    admitted = []
    records = []
    for k, hands in jobs:
        why = Counter()
        bound = []
        for j, (hero, mass) in enumerate(hands):
            q = hero.kit.apply().hand
            if k in fixed:
                pack, why_not = fixed[k], ""
            else:
                pack, why_not = projection(k, hero)
            why[why_not] += mass
            value = hero
            priceinfo = {
                "suit": "unchanged",
                "shield": "",
                "extra": "",
                "work": "",
                "speed": q.entry.seat.speed,
            }
            if why_not == "unlisted-class":
                priceinfo.update(suit="unknown", work="no-source-bound-inventory")
            elif why_not or (light and k[0] in PLATE):
                value, pack, priceinfo = repack(k, hero, why_not, light)
            records.append(
                dict(
                    identity=k[0],
                    role=k[1],
                    variant=k[2],
                    hand=j,
                    mass=mass,
                    initial=why_not or "accepted",
                    ac=q.armor,
                    now=value.kit.apply().hand.armor,
                    priorSpeed=q.entry.seat.speed,
                    **priceinfo,
                    load="" if not pack else pack.load,
                    capacity="" if not pack else pack.capacity,
                    cash="" if not pack else pack.price,
                    unwritten="" if not pack else " ".join(pack.unknown),
                    priced=int(pack is not None),
                    rankEligible=False,
                )
            )
            if pack is not None:
                bound.append((value, mass, pack))
        require(why.total() == 10**12, "raw mass")
        if len(bound) == len(hands):
            admitted.append((k, tuple(bound)))
    return records, (admitted, opt, boards, cost)
