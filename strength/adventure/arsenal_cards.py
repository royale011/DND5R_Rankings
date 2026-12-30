"""Real, affordable tools for extra L13 careers. Preserve the measured growth shares."""

import json
from collections import Counter
from functools import lru_cache
from pathlib import Path

from strength.adventure import expedition_stock as old
from strength.adventure import inputs
from strength.adventure.chain_catalog import read, require
from strength.adventure.fort_cards import Tool
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest
from strength.resources.cold_cards import options

JOBS = ("Kindred", "Tamer", "Mystic", "Psion", "Warlord")
ITEMS = {
    "Dagger": 49,
    "Light Crossbow": 110,
    "Rapier": 157,
    "Shortbow": 177,
    "Shortsword": 179,
}
DICE = {"Dagger": 4, "Light Crossbow": 8, "Rapier": 8, "Shortbow": 6, "Shortsword": 6}
STYLES = ("issued", "bow")
RAPIER = ("Chieftain", "Commander", "Noble", "Packleader", "Paragon")
SHIELD = ("Chieftain", "Commander", "Paragon")
KIT = old.kit
GEAR = old.gear
PACK = old.PACK


@lru_cache(None)
def sources():
    old_evidence, _ = old.source()
    evidence = {cls: old_evidence[cls] for cls in JOBS}
    for c in JOBS:
        require("simple" in evidence[c]["weapons"], "no simple training")
    require(
        "Light property" in str(evidence["Kindred"]["weapons"])
        and "shield" in evidence["Tamer"]["armor"]
        and "medium" in evidence["Tamer"]["armor"]
        and "light" in evidence["Mystic"]["armor"]
        and "medium" in evidence["Warlord"]["armor"]
        and "light" in evidence["Kindred"]["armor"],
        "unverified training",
    )
    raw = json.loads(
        (ROOT / evidence["Warlord"]["file"]).read_text(encoding="utf-8-sig")
    )
    for i, choice, match in (
        (211, "Chieftain", ("shields", "martial weapons")),
        (221, "Commander", ("shields", "martial weapons")),
        (228, "Dancer", ("Dexterity", "Charisma", "not wearing armor")),
        (238, "Dreadlord", ("heavy armor",)),
        (249, "Noble", ("rapiers",)),
        (252, "Noble", ("Charisma", "maximum 2", "shield")),
        (260, "Packleader", ("martial weapons",)),
        (269, "Paragon", ("martial weapons", "shields")),
        (270, "Paragon", ("Dueling", "Defense")),
    ):
        z = raw["subclassFeature"][i]
        require(
            z["subclassShortName"] == choice
            and z["level"] <= 13
            and all(n in str(z["entries"]) for n in match),
            "wrong presence",
        )
        evidence[str(i)] = digest(z)
    require(raw["classFeature"][71]["name"] == "Extra Attack", "wrong strike count")
    pub = ROOT / "docs/work-notes/published-coverage"
    for name in ("warlord_pack.py", "warlord_pack_cards.py", "physiology.py"):
        evidence[name] = sha((pub / name).read_bytes())
    for name, ix in ITEMS.items():
        t = read("items-base.json", f"/baseitem/{ix}")
        props = t["property"]
        require(
            t["source"] == "XPHB"
            and t["name"] == name
            and t["dmg1"] == f"1d{DICE[name]}"
            and t["dmgType"] == "P"
            and (t["weaponCategory"] == "martial") == (name in ("Rapier", "Shortsword"))
            and (
                name.endswith("bow")
                and t["range"] == "80/320"
                and "A|XPHB" in props
                and "2H|XPHB" in props
                and ("LD|XPHB" in props) == (name == "Light Crossbow")
                or not name.endswith("bow")
                and "F|XPHB" in props
            )
            and (name != "Shortsword" or "L|XPHB" in props)
            and (name != "Dagger" or "T|XPHB" in props and t["range"] == "20/60"),
            "different item",
        )
        evidence[name] = digest(t)
    for name in (
        "Studded Leather Armor",
        "Breastplate",
        "Shield",
        "Arrows (20)",
        "Quiver",
        "Bolts (20)",
        "Crossbow Bolt Case",
        "Component Pouch",
        PACK,
        "Traveler's Clothes",
    ):
        evidence[name] = GEAR.item(name)["hash"]
    return evidence


def presence(identity):
    if identity.startswith("base:"):
        return ""
    return identity.split("/")[1].removesuffix("'s Presence")


def describe(p):
    return (
        p.stats,
        p.kit.apply().hand.armor,
        tuple((x.name, x.hit, x.flat, x.faces, x.reach) for x in (p.far, p.close)),
    )


def coverage(rows):
    total = {}
    with inputs.full_vocabulary():
        body = __import__("physiology")
        rule = __import__("warlord_pack")
        require(
            Path(rule.__file__).resolve()
            == ROOT / "docs/work-notes/published-coverage/warlord_pack.py",
            "unknown source",
        )
        for k, hands in rows:
            name = k[0]
            cls = hands[0][0].kit.apply().hand.cls
            require(body.SHEETS[cls][0][0] == 8, "strength")
            weights = Counter()
            for p, m in hands:
                weights[describe(p)] += m
            raw = Counter()
            for w, (card,) in options(name, 13, 0, 0):
                pub = card["publication"]
                weapons = tuple(
                    (a["name"], a["hit"], a["flat"], a["die"], a["range"])
                    for a in pub["weapon"]
                )
                shape = (tuple(card["stat"]), card["ac"], weapons)
                raw[shape] += round(w * 10**12)
                if cls == "Warlord":
                    entry = pub["warlordPack"]
                    short = presence(name)
                    stats = rule.score_array(short, 13, entry["feat"])
                    require(
                        stats[0] == 8
                        and tuple((n - 10) // 2 for n in stats) == shape[0]
                        and entry["presence"] == short
                        and entry["feat"]
                        in (
                            "",
                            "Helping Hand",
                            "Tactical Combatant",
                            "Synchronized Combatant",
                        )
                        and (entry["kit"] == "shield") == (weapons[0][0] == "Dagger")
                        and entry["style"]
                        == (
                            ("Dueling" if entry["kit"] == "shield" else "Defense")
                            if short == "Paragon"
                            else ""
                        ),
                        "unknown training",
                    )
                else:
                    require(
                        body.scores(cls, 13, "", 0)[0] == 8 and shape[0][0] == -1,
                        "changed physical score",
                    )
            require(
                raw.keys() == weights.keys()
                and sum(weights.values()) == 10**12
                and sum(abs(raw[t] - weights[t]) for t in raw) <= 9,
                "weight mismatch",
            )
            total[name] = digest([[s, w, weights[s]] for s, w in sorted(raw.items())])
    return total


def setup(cls, short, dex, cha, shield):
    require(
        not shield or (cls == "Warlord" and short in SHIELD) or cls == "Tamer",
        "no shield",
    )
    if cls == "Warlord" and short == "Dancer":
        return "", 10 + dex + cha
    if cls == "Psion":
        return "", 10 + dex
    medium = cls in ("Tamer", "Warlord")
    suit = "Breastplate" if medium else "Studded Leather Armor"
    ac = GEAR.item(suit)["ac"] + (min(2, dex) if medium else dex)
    if shield:
        ac += GEAR.item("Shield")["ac"]
    if cls == "Warlord":
        if short == "Noble":
            ac += min(cha, 2)
        if short == "Paragon" and not shield:
            ac += 1
    return suit, ac


def bind(key, p, arm):
    h = p.kit.apply().hand
    cls = h.cls
    short = presence(key[0]) if cls == "Warlord" else ""
    original = cls == "Warlord"
    require(
        cls in JOBS
        and arm in STYLES
        and p.stats[0] == -1
        and p.training == ((cls, 13),)
        and not h.gear
        and not h.wings
        and p.attacks == 1 + int(original),
        "wrong identity",
    )
    shield = p.far.name == "Dagger" if original else cls == "Tamer"
    dex, cha = p.stats[1], p.stats[5]
    require(
        setup(cls, short, dex, cha, shield)[1] == h.armor,
        "existing armor not justified",
    )
    close = (
        "Rapier" if short in RAPIER else "Shortsword" if cls == "Kindred" else "Dagger"
    )
    if original:
        require(
            p.close.name == close and p.far.name in ("Dagger", "Light Crossbow"),
            "wrong growth",
        )
    else:
        require(
            p.close.name == "熟练近战武器" and p.far.name == "熟练远程武器",
            "fixed weapon",
        )
    if arm == "bow" and cls == "Tamer":
        shield = False
    far = (
        "Dagger"
        if shield
        else "Light Crossbow"
        if cls in ("Warlord", "Kindred") and arm == "issued"
        else "Shortbow"
    )
    suit, ac = setup(cls, short, dex, cha, shield)
    require(not (shield and far.endswith("bow")), "two hands unavailable")
    plus = 2 if short == "Paragon" and shield else 0
    melee = Tool(close, 5 + dex, dex + plus, 1, DICE[close], 5, 5)
    weapon = Tool(
        far,
        5 + dex,
        dex + plus,
        1,
        DICE[far],
        20 if shield else 80,
        60 if shield else 320,
    )
    if original and arm == "issued":
        require(melee == p.close and weapon == p.far, "modified named equipment")
    issued = p._replace(close=melee, far=weapon)
    if ac != h.armor:
        require(
            cls == "Tamer" and ac == h.armor - 2 and arm == "bow", "unconfirmed defense"
        )
        a = issued.kit.origin.aid
        issued = issued._replace(
            kit=issued.kit._replace(
                origin=issued.kit.origin._replace(
                    aid=a._replace(hand=a.hand._replace(armor=ac))
                )
            )
        )
    require(issued.kit.apply().hand.armor == ac, "armor mismatch")
    goods = Counter({PACK: 1, "Traveler's Clothes": 1, close: 1})
    if suit:
        goods[suit] += 1
    if p.spells or h.spells:
        goods["Component Pouch"] += 1
    limit = 6 if shield else 40
    if shield:
        goods.update({"Shield": 1, "Dagger": limit})
    else:
        bolts = far == "Light Crossbow"
        goods.update(
            {
                far: 1,
                ("Bolts (20)" if bolts else "Arrows (20)"): 2,
                ("Crossbow Bolt Case" if bolts else "Quiver"): 2,
            }
        )
    weight = sum(n * GEAR.item(item)["hundredths"] for item, n in goods.items())
    coins = sum(n * GEAR.item(item)["cp"] for item, n in goods.items())
    require(weight <= 12000 and coins <= old.LIMIT, "unfunded")
    bag = KIT.forge.kits.Pack(
        cls, 12000, weight, old.LIMIT - coins, *KIT.forge.kits.contents(PACK), ()
    )
    return (
        issued,
        bag,
        {
            "close": list(melee),
            "far": list(weapon),
            "armor": ac,
            "shield": shield,
            "price": coins,
            "load": weight,
            "capacity": 12000,
            "ammo": limit,
            "goods": sorted(goods.items()),
        },
    )


def config(src):
    sources()
    jobs, opt, panels, cost = KIT.forge.base.timing.load(
        [src / n for n in KIT.forge.base.tr.NAMES], src / "health", "whole"
    )
    eligible = [
        (k, h)
        for k, h in jobs
        if k[1] in ("base", "subclass") and h[0][0].kit.apply().hand.cls in JOBS
    ]
    require(len(eligible) == 33, "missing candidate")
    each = coverage(eligible)
    manifest = []
    both = {}
    for arm in STYLES:
        deck = []
        for ix, (key, hands) in enumerate(eligible):
            chosen = []
            for j, (p, m) in enumerate(hands):
                actor, pack, details = bind(key, p, arm)
                manifest.append([ix, j, list(key), arm, m, each[key[0]], details])
                chosen.append((actor, m, pack))
            deck.append((key, chosen))
        both[arm] = (deck, opt, panels, cost)
    return manifest, both
