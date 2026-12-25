"""Two days of supplies in Landro. Match existing items before procuring missing stock."""

from collections import Counter
from contextlib import contextmanager
from functools import lru_cache
from typing import NamedTuple
from unittest.mock import patch

from strength.adventure import burden_sheets as gear
from strength.adventure import choice_climb as climb
from strength.adventure import choice_continue as rest
from strength.adventure import fort_units
from strength.adventure.chain_catalog import require

ROPE, WATER, FOOD = "Rope", "Waterskin", "Rations"
ITEMS = ("second", ROPE, ROPE, *([WATER] * 16), *([FOOD] * 8))
GOODS = (ROPE, WATER, FOOD)
ORIGINAL = fort_units.Body.__init__


class Pack(NamedTuple):
    name: str
    capacity: int
    load: int
    price: int
    rope: int
    water: int
    food: int
    unknown: tuple


@lru_cache(None)
def audit():
    require(
        tuple(400 if x == "second" else gear.item(x)["hundredths"] for x in ITEMS)
        == climb.LUGGAGE,
        "changed unit weight",
    )
    warden = gear.read("class/class-druid.json")["classFeature"][23]
    require(
        warden["name"] == "Warden"
        and warden["source"] == "XPHB"
        and "Medium Armor" in str(warden),
        "need medium training",
    )
    return gear.item_weights()


@lru_cache(None)
def contents(label):
    stock = Counter()
    for item in gear.catalog()[2][label]["packContents"]:
        key = item if isinstance(item, str) else item["item"]
        stock[key.split("|")[0]] = (
            1 if isinstance(item, str) else item.get("quantity", 1)
        )
    return tuple(stock[k.lower()] for k in GOODS)


@lru_cache(None)
def standard(name, stats, armor, tags):
    choices = (
        [0, 4, 8, 12]
        if name
        in (
            "Artificer",
            "Cleric",
            "Druid",
            "Ranger",
            "Bard",
            "Wizard",
            "Sorcerer",
            "Warlock",
            "Paladin",
        )
        else [0]
    )
    matches = [
        f
        for f in choices
        if tuple((x - 10) // 2 for x in gear.attributes(name, 13, f)) == stats
    ]
    require(matches, "unpriced ASI")
    b = gear.kit(name, 13, feat_at=matches[0])
    require(
        len({gear.attributes(name, 13, f)[0] for f in matches}) == 1,
        "ambiguous strength",
    )
    carried = b["load100"]
    purse = b["unissuedCp"]
    defense = b["baseAC"]
    if name == "Druid":
        # A preselected Warden in this control. Never give a Magician medium armor.
        require(b["armor"] == "Leather Armor" and b["shield"], "no replacement")
        carried += (
            gear.item("Breastplate")["hundredths"] - gear.item(b["armor"])["hundredths"]
        )
        purse -= gear.item("Breastplate")["cp"]
        defense = 14 + min(2, stats[1]) + 2
    require(
        purse >= 0 and defense + 3 * int(name in ("Wizard", "Sorcerer")) == armor,
        "unfunded armor " + name,
    )
    unknown = []
    masses = audit()
    for k in tags:
        x = masses[k][3]
        if x is None:
            unknown.append(k)
        else:
            carried += round(100 * x)
    (pack,) = [k for k, n, m in b["items"] if k in gear.supply.PACKS and n == 1]
    return Pack(name, b["normal100"], carried, purse, *contents(pack), tuple(unknown))


def kit(h):
    sheet = h.kit.apply().hand
    require(h.training == ((sheet.cls, 13),), "not a single class")
    return standard(sheet.cls, h.stats, sheet.armor, sheet.gear)


class Shipment(NamedTuple):
    equipment: tuple
    stock: tuple
    procured: tuple
    stored: tuple
    purchase: int
    headroom: tuple

    def owners(self, active=(0, 1, 2, 3)):
        # Only survivors' rations and skins are needed after a casualty. The
        # original route checks access to packs before allowing redistribution.
        if not active:
            return None
        remaining = {i: self.headroom[i] for i in active}
        owners = [None] * len(ITEMS)
        # Keep food and water with their intended users wherever possible.
        for j in (*range(19, 27), *range(3, 19)):
            i = (j - 3) % 4
            if i in active and remaining[i] >= climb.LUGGAGE[j]:
                owners[j] = i
                remaining[i] -= climb.LUGGAGE[j]
        for j, weight in enumerate(climb.LUGGAGE):
            if owners[j] is not None or (j >= 3 and (j - 3) % 4 not in active):
                continue
            carrier = max(active, key=remaining.__getitem__)
            if remaining[carrier] < weight:
                return None
            owners[j] = carrier
            remaining[carrier] -= weight
        require(all(k >= 0 for k in remaining.values()), "overburden")
        return tuple(owners)


@lru_cache(8192)
def provision(team):
    require(len(team) == 4 and len(ITEMS) == len(climb.LUGGAGE), "incomplete roster")
    # Two days are the declared expedition. Set surplus rations aside before
    # departure. Do not sell them. Spare ropes stay in their original packs.
    counts = [2, 16, 8]
    remaining = []
    stored = []
    for p in team:
        load = p.load
        for j, n in enumerate((p.rope, p.water, p.food)):
            offered = min(counts[j], n)
            if j == 2:
                offered = min(n, 2)
            counts[j] -= offered
            load -= offered * gear.item(GOODS[j])["hundredths"]
        surplus = max(0, p.food - 2)
        load -= surplus * gear.item(FOOD)["hundredths"]
        stored.append(surplus)
        remaining.append(p.capacity - load - 400)
    # Any remaining rations can be reassigned to members without their own.
    for i, n in enumerate(stored):
        used = min(n, counts[2])
        stored[i] -= used
        counts[2] -= used
    cp = sum(q * gear.item(k)["cp"] for q, k in zip(counts, GOODS, strict=True))
    require(
        cp <= sum(z.price for z in team) and min(remaining) >= 0, "unfunded supplies"
    )
    supply = Shipment(
        team,
        tuple(n - counts[i] for i, n in enumerate((2, 16, 8))),
        tuple(counts),
        tuple(stored),
        cp,
        tuple(remaining),
    )
    require(
        sum(p.load for p in team)
        - sum(stored) * 200
        + sum(
            gear.item(k)["hundredths"] * n for k, n in zip(GOODS, counts, strict=True)
        )
        + 400
        == sum(p.capacity - 400 - h for p, h in zip(team, supply.headroom, strict=True))
        + sum(climb.LUGGAGE),
        "stock duplicated",
    )
    return supply


def prepaid(p, i, pos, entry=None):
    ORIGINAL(p, i, pos, entry)
    if entry is not None and p.level("Sorcerer") == 13:
        require(
            p.ac == 13 + entry.stats[1] and "Mage Armor" in p.available and not p.used,
            "unearned defense",
        )
        require(fort_units.Body.pay(p, "Mage Armor", 1) == 1, "unfunded spell")
        p.spent = False


@contextmanager
def travel(plan):
    def issue(names, pooled=False):
        require(
            tuple(p.name for p in plan.equipment) == names and not pooled,
            "swapped owner",
        )
        assigned = plan.owners()
        require(assigned is not None, "no viable carrying plan")
        return assigned

    def redistribute(party):
        require(
            tuple(p.name for p in plan.equipment) == tuple(p.name for p in party),
            "changed owners",
        )
        return plan.owners(tuple(p.i for p in party if p.awake))

    with (
        patch.object(climb, "loadout", issue),
        patch.object(rest, "redistribute", redistribute),
    ):
        yield
