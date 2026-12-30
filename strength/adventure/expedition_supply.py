"""Mundane expedition supplies. Inputs stop at the party's information boundary."""

import json
from functools import lru_cache

from .field_profiles import require
from .live_pilot import HERE, ROOT
from .validation import digest

CREW = ("Wizard", "Cleric", "Warlock", "Rogue")
PACKS = (
    "Burglar's Pack",
    "Priest's Pack",
    "Scholar's Pack",
    "Explorer's Pack",
    "Dungeoneer's Pack",
    "Entertainer's Pack",
)
STOCK = (
    "Rope",
    "Healer's Kit",
    "Rations",
    "Waterskin",
    "Climber's Kit",
    "Grappling Hook",
    "Block and Tackle",
)
TAGS = ("hills", "ruins")


def evidence():
    src = json.loads((HERE / "expedition_sources.json").read_bytes())
    items = {}

    @lru_cache(None)
    def load(name):
        return json.loads((ROOT / "5etools-src/data" / name).read_bytes())

    for key, (name, pointer, fingerprint) in src.items():
        row = load(name)
        for part in pointer.split("/")[1:]:
            row = row[int(part)] if isinstance(row, list) else row[part]
        require(digest(row) == fingerprint, "changed equipment or rule " + key)
        items[key] = row
    return src, items


def catalog():
    pins, items = evidence()
    table = {
        a.split("|")[0].removeprefix("{@item "): (b, c)
        for a, b, c in items["prices"]["rows"]
    }
    prices = {}
    for k in (*PACKS, *STOCK):
        weight, cost = table[k]
        lb = float(weight.split()[0].replace("½", ".5"))
        amount, unit = cost.split()
        cp = int(amount) * {"GP": 100, "SP": 10, "CP": 1}[unit]
        item = items[k]
        require(cp == item["value"], "check cost " + k)
        prices[k] = {"cp": cp, "lb": lb, "inventoryLb": item["weight"]}
    classes = {}
    for key, v in items.items():
        if not pins[key][0].startswith("class/"):
            continue
        picks = {}
        for letter, row in v["defaultData"][0].items():
            kits = [
                k for k in PACKS for e in row if e.get("item") == k.lower() + "|xphb"
            ]
            require(len(kits) <= 1, "ambiguous package")
            pack = kits[0] if kits else None
            content = {}
            for e in items[pack]["packContents"] if pack else ():
                name = e if type(e) is str else e["item"]
                n = 1 if type(e) is str else e.get("quantity", 1)
                content[name.split("|")[0]] = n
            picks[letter] = {
                "pack": pack,
                "cash": sum(e.get("value", 0) for e in row),
                "contents": content,
            }
        classes[key] = picks
    require(
        len(classes) == 13 and items["higher"]["entries"][2]["rows"][0][0] == "2–4",
        "revisit starting choices",
    )
    return {"sources": pins, "prices": prices, "classes": classes}


def party(catalog, classes=CREW):
    """Keep class pack and unspent class coins only. No gold alternative on top."""
    require(len(classes) == 4, "four pack owners required")
    rows = [catalog["classes"][k]["A"] for k in classes]
    require(all(r["pack"] for r in rows), "unverified starter pack")
    return {
        "cash": sum(r["cash"] for r in rows),
        "packs": [r["pack"] for r in rows],
        "contents": {
            name: sum(r["contents"].get(name.lower(), 0) for r in rows)
            for name in STOCK
        },
    }


def departure(
    catalog, *, terrain, days=8, refill=True, first_aid=True, classes=CREW, spent=0
):
    """One reproducible procurement policy, not an estimate of actual choices.

    No room, foe, dice seed, DC, exact obstacle or party score is an input.
    Reserve round-trip supplies before optional equipment.
    """
    require(
        set(terrain) <= set(TAGS)
        and type(days) is int
        and days >= 1
        and type(first_aid) is type(refill) is bool
        and type(spent) is int
        and spent >= 0,
        "unknown briefing",
    )
    start = party(catalog, classes)
    require(spent <= start["cash"], "overspent before departure")
    cash = start["cash"] - spent
    carried = dict(start["contents"])
    journal = []

    def offer(item, n, why):
        nonlocal cash
        count = max(0, n - carried[item])
        if count == 0:
            return True
        price = count * catalog["prices"][item]["cp"]
        buy = price <= cash
        if buy:
            cash -= price
            carried[item] += count
        journal.append(
            {
                "item": item,
                "count": count,
                "cp": price,
                "paid": buy,
                "why": why,
                "balance": cash,
            }
        )
        return buy

    supported = offer("Rations", 4 * days, "round-trip") and offer(
        "Waterskin", 8 if refill else 8 * days, "water"
    )
    if supported and first_aid:
        offer("Healer's Kit", 1, "field care")
    if supported and "hills" in terrain:
        # Two general-purpose lines. An actual anchor and sufficient reach
        # will be checked on site, after observing the terrain.
        offer("Rope", 2, "steep country")
        offer("Grappling Hook", 1, "steep country")
    weights = []
    for key in ("lb", "inventoryLb"):
        weight = sum(catalog["prices"][k][key] for k in start["packs"])
        weight += sum(
            (carried[k] - start["contents"][k]) * catalog["prices"][k][key]
            for k in STOCK
        )
        weights.append(weight)
    return {
        "initial": start,
        "spent": spent,
        "days": days,
        "refill": refill,
        "terrain": sorted(terrain),
        "journal": journal,
        "stock": carried,
        "cash": cash,
        "lb": weights,
        "provisioned": supported,
        "exceedsPartyCapacity": bool(classes == CREW and max(weights) > 480),
    }


def study(catalog):
    plans = {
        k: departure(catalog, terrain=tags, **options)
        for k, tags, options in [
            ("basic", (), {}),
            ("hills", TAGS, {}),
            ("noKit", TAGS, {"first_aid": False}),
            ("thin", TAGS, {"spent": 1800}),
            ("dry", TAGS, {"refill": False}),
        ]
    }
    # One seat at a time. This is pack A only; no subclass wealth or
    # additional trait, not a probability distribution over initial gear.
    seats = {}
    for k in catalog["classes"]:
        group = (*CREW[:3], k)
        seats[k] = {
            tag: departure(catalog, terrain=terrain, classes=group)
            for tag, terrain in (("base", ()), ("hills", TAGS))
        }
    return {"plans": plans, "comparison": seats}
