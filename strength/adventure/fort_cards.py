"""Join offensive actions to the actual previously priced opening, including named builds."""

import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path
from typing import NamedTuple
from unittest.mock import patch

from . import station_cards as old
from .chain_catalog import require
from .station_trials import SIGNATURE, dispatch
from .validation import digest

SPELLS = frozenset(
    (
        "Counterspell",
        "Shield",
        "Mage Armor",
        "Misty Step",
        "Fireball",
        "Magic Missile",
        "Disintegrate",
        "Synaptic Static",
        "Spirit Guardians",
        "Divine Smite",
        "Cure Wounds",
        "Healing Word",
        "Mass Healing Word",
        "Mass Cure Wounds",
        "Heal",
        "Wall of Force",
        "Hypnotic Pattern",
        "Hold Monster",
        "Banishment",
        "Vitriolic Sphere",
        "Shatter",
        "Hunter's Mark",
        "Hex",
        "Dimension Door",
        "Death Ward",
        "Spare the Dying",
        "Bless",
        "Aid",
        "Lesser Restoration",
        "Fly",
        "Dispel Magic",
        "Web",
        "Slow",
    )
)
CANTRIPS = {
    "Cleric": "Sacred Flame",
    "Druid": "Starry Wisp",
    "Sorcerer": "Fire Bolt",
    "Warlock": "Eldritch Blast",
    "Bard": "Vicious Mockery",
    "Wizard": "Ray of Frost",
    "Artificer": "Fire Bolt",
}
ARMS = {
    "Ref": ("Spear", "Shortbow"),
    "Guard": ("Longsword", "Dagger"),
    "Guide": ("Dagger", "Shortbow"),
    "Rogue": ("Shortsword", "Shortbow"),
    "Ranger": ("Scimitar", "Longbow"),
    "Fighter": ("Shortsword", "Longbow"),
    "Monk": ("Unarmed", "Dagger"),
    "Paladin": ("Longsword", "Javelin"),
    "Barbarian": ("Greataxe", "Handaxe"),
    "Cleric": ("Mace", None),
    "Druid": ("Quarterstaff", None),
    "Sorcerer": ("Dagger", "Dagger"),
    "Warlock": ("Dagger", "Dagger"),
    "Bard": ("Dagger", "Dagger"),
    "Wizard": ("Quarterstaff", "Dagger"),
    "Artificer": ("Dagger", "Dagger"),
}
DICE = {
    "Dagger": 4,
    "Shortsword": 6,
    "Shortbow": 6,
    "Longbow": 8,
    "Longsword": 8,
    "Greataxe": 12,
    "Mace": 6,
    "Quarterstaff": 6,
    "Javelin": 6,
    "Spear": 6,
    "Handaxe": 6,
    "Unarmed": 10,
    "Scimitar": 6,
}
RANGE = {
    "Dagger": (20, 60),
    "Longbow": (150, 600),
    "Shortbow": (80, 320),
    "Javelin": (30, 120),
    "Handaxe": (20, 60),
}


class Tool(NamedTuple):
    name: str
    hit: int
    flat: int
    count: int
    faces: int
    reach: int
    limit: int
    crit: int = 20


class Combatant(NamedTuple):
    kit: old.Kit
    stats: tuple
    saves: tuple
    training: tuple
    school: str
    dc: int
    attacks: int
    close: Tool
    far: Tool | None
    spells: tuple
    trick: str
    agonizing: bool = False
    mind: bool = False

    def levels(self, name):
        return next((lv for k, lv in self.training if k == name), 0)


def arm(cls, stats, ranged, pb):
    name = ARMS[cls][ranged]
    if not name:
        return None
    strength, dex = stats[:2]
    mod = (
        dex
        if name.endswith("bow")
        else max(strength, dex)
        if cls == "Monk" or name in ("Dagger", "Shortsword", "Scimitar")
        else strength
    )
    low, high = RANGE[name] if ranged else (5, 5)
    return Tool(name, pb + mod, mod, 1, 10 if cls == "Monk" else DICE[name], low, high)


def imported(d):
    return Tool(
        d["name"],
        d["hit"],
        d["flat"],
        d.get("dice", 1),
        d["die"],
        d.get("range", 5),
        d.get("longRange", d.get("range", 5)),
        d.get("crit", 20),
    )


def ordinary(c):
    cls = c["cls"]
    weapon = c.get("publication", {}).get("weapon")
    if weapon:
        far, near = map(imported, weapon[:2])
    else:
        require(cls in ARMS, "unbound weapon " + cls)
        near, far = (arm(cls, c["stat"], r, c["pb"] if cls != "Ref" else 0) for r in (0, 1))
    prepared = sorted((set(c["known"]) - set(c["free"]) - set(c["arcanum"])) & SPELLS)
    # One preselected attack cantrip from the printed class list, never a
    # reassignment in response to an enemy. Generated profiles omit cantrips.
    trick = CANTRIPS.get(cls, "")
    return [
        c["stat"],
        c["save"],
        [[cls, 13]],
        c["short"],
        c["dc"],
        c["atts"],
        near,
        far,
        prepared,
        trick,
        cls == "Warlock",
        False,
    ]


def named(c):
    q = old.base.inputs(c)
    far, near = map(imported, q["weapons"][:2])
    level = sorted(c["levels"].items())
    spells = sorted((set(q["known"]) - set(q["free"]) - set(q["arcanum"])) & SPELLS)
    inv = q["invocations"]
    agonizing = "Agonizing Blast (Eldritch Blast)" in inv
    return [
        [c["modifiers"][k] for k in ("str", "dex", "con", "int", "wis", "cha")],
        q["saves"],
        level,
        "/".join(q["subclass"].values()),
        8 + 5 + q["primary"],
        c["action_economy"]["weapon_attacks_per_Attack"],
        near,
        far,
        spells,
        "Eldritch Blast" if agonizing else "",
        agonizing,
        "Eldritch Mind" in inv,
    ]


def shard(args):
    root, out, i, n = args
    with patch.object(old.base, "stock", ordinary):
        result = old.base.part(int(i), int(n))
    if not int(i):
        for r in json.loads((Path(root) / "openings.json").read_bytes()):
            if r["level"] == 13 and r["role"] == "build":
                c = old.base.card(Path(root) / "cards", r["key"], 13, r["variant"])
                require(digest(c) == r["source"], "changed manuscript")
                result[r["source"]] = named(c)
    (Path(out) / f"{i}.json").write_text(json.dumps(list(result.items())), encoding="utf8")


def load(paths, signature):
    root, body, casts, initial, prices, stock, extra, actions = paths
    oldcards = old.load(*paths[:7], SIGNATURE)
    raw = json.loads((actions / "sums.json").read_bytes())
    require(digest(raw) == signature and len(dict(raw)) == len(raw) == 4366, "changed attack cards")
    extra_actions = dict(raw)

    def rows(folder, name):
        return json.loads((folder / (name + ".json")).read_bytes())

    physical = rows(initial, "profiles")
    saves = rows(body, "bodies")
    ability = rows(casts, "spells")
    ledger = rows(prices, "extra")
    supply = rows(stock, "stock")
    prev = rows(extra, "controls")
    cut = old.base.costs.roster.Seat._fields.index("swift")
    index = {}
    for key, g in oldcards.items():
        for kit in g:
            item = kit.origin
            a = item.aid
            h = a.hand
            tag = key, h.entry.seat[:cut], h.entry[1:], h[1:-1], a[1:], item[1:], kit[1:]
            require(index.setdefault(tag, kit) == kit, "ambiguous kit")
    out = defaultdict(Counter)
    for r in rows(root, "openings"):
        if r["level"] != 13:
            continue
        k = r["key"], r["role"], r["variant"], 13
        src = r["source"]
        b = saves[src]
        skills = old.base.actor(r["scores"], r["trained"], r["rogue"], r["silver"])
        seat = skills, *b[:-1], (tuple(b[-1][0]), tuple(b[-1][1]), b[-1][2])
        choices, adv, boost = supply[src]
        strength, adept, controls = prev[src]
        tag = (
            k,
            seat,
            tuple(ability[src]),
            tuple(tuple(x) if isinstance(x, list) else x for x in physical[src]),
            tuple(ledger[src]),
            (tuple(map(tuple, choices)), adv, boost),
            (strength, tuple(map(tuple, controls)), adept),
        )
        stats, save, main, short, dc, atts, near, far, spells, trick, ab, mind = extra_actions[src]
        entry = Combatant(
            index[tag],
            tuple(stats),
            tuple(save),
            tuple(map(tuple, main)),
            short,
            dc,
            atts,
            Tool(*near),
            Tool(*far) if far else None,
            tuple(spells),
            trick,
            ab,
            mind,
        )
        require(entry.saves[0] == entry.kit.strength_save, "wrong defense")
        out[k][entry] += F(str(r["mass"]))
    require(out.keys() == oldcards.keys(), "missing identity")
    for k, group in out.items():
        total = sum(group.values())
        by = Counter()
        for v in group:
            group[v] /= total
            by[v.kit] += group[v]
        require(by == oldcards[k], "changed opening")
    return dict(out)


if __name__ == "__main__":
    if sys.argv[1] == "part":
        shard(sys.argv[2:])
    else:
        dispatch("fort_cards", sys.argv[1:-1], int(sys.argv[-1]))
