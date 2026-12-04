"""Inputs, move descriptions and access conditions for the resource calibration."""
from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path
from statistics import median

from dpr.core.reference import LEVEL_REFERENCES

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "5etools-src/data"
OUT = ROOT / "docs/work-notes/dpr-class-matrix"
CLASSES = dict(zip("Barbarian Bard Cleric Druid Fighter Monk Paladin Ranger Rogue Sorcerer Warlock Wizard Artificer".split(),
                   "野蛮人 吟游诗人 牧师 德鲁伊 战士 武僧 圣武士 游侠 游荡者 术士 魔契师 法师 奇械师".split()))
CASES = {**CLASSES, "EldritchKnight":"奥法骑士", "ValorTurret":"勇气诗人 CME 炮台"}


def turret_levels(level):
    fighter=1+int(level>=14)
    warlock=min(2,max(0,level-1))
    return fighter,warlock,level-fighter-warlock


LANES = ("close_sustained", "ranged_sustained", "close_burst", "ranged_burst", "close_aoe", "ranged_aoe")
CN = dict(zip(LANES, ("近距持续", "远程持续", "近距爆发", "远程爆发", "近距范围", "远程范围")))
TIER_LEVELS = ((1, 4), (5, 10), (11, 16), (17, 20))


@lru_cache(None)
def read(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def tier(level):
    return next(i for i, (a, b) in enumerate(TIER_LEVELS, 1) if a <= level <= b)


def proficiency(level):
    return 2 + (level - 1) // 4


def primary(level):
    return 3 + int(level >= 4) + int(level >= 8)


def cantrip(level):
    return 1 + sum(level >= x for x in (5, 11, 17))


@lru_cache(None)
def spell_data():
    from dpr.published_sources import published_spells
    return published_spells(read)


def knows(cls, level, spell):
    obj, owners = spell_data()[spell]
    if cls=="EldritchKnight":return level>=3 and "Wizard" in owners
    if cls=="ValorTurret":
        _,w,b=turret_levels(level)
        bard_picks={"Thunderwave":1,"Dissonant Whispers":1,"Thunderclap":1,"True Strike":1,"Shatter":3,
                    "Glyph of Warding":5,"Polymorph":7,"Fount of Moonlight":7,"Synaptic Static":9,"Animate Objects":9,
                    "Conjure Minor Elementals":10,"Scorching Ray":10,"Fireball":11,"Chain Lightning":11,
                    "Conjure Woodland Beings":12,"Spellfire Flare":13,"Conjure Celestial":13,"Bigby's Hand":14,
                    "Sunburst":15,"Summon Celestial":16}
        warlock_picks={"Eldritch Blast":1,"Green-Flame Blade":1,"Hex":1,"Armor of Agathys":1,"Arms of Hadar":2}
        return b>=bard_picks.get(spell,100) or w>=warlock_picks.get(spell,100)
    return cls in owners or (cls == "Bard" and level >= 10 and obj["level"]>0 and bool(owners & {"Wizard", "Druid", "Cleric"}))


@lru_cache(None)
def slots(cls, level):
    if cls=="ValorTurret":
        _,w,b=turret_levels(level)
        return tuple(sorted((slots("Bard",b) if b else ())+(slots("Warlock",w) if w else ()),reverse=True))
    if cls=="EldritchKnight":
        ek=next(s for s in read("class/class-fighter.json")["subclass"] if s["name"]=="Eldritch Knight" and s["source"]=="XPHB")
        table=next(g for g in ek["subclassTableGroups"] if "rowsSpellProgression" in g)
        return tuple(sorted((i for i,n in enumerate(table["rowsSpellProgression"][level-1],1) for _ in range(n)),reverse=True))
    data = read(f"class/class-{cls.lower()}.json")
    char = next(c for c in data["class"] if c["source"] in ("EFA", "XPHB"))
    if cls == "Warlock":
        rank = min((level + 1) // 2, 5)
        result = [rank] * (1 + (level >= 2) + (level >= 11) + (level >= 17))
        return tuple(sorted(result, reverse=True))
    table = next((g for g in char.get("classTableGroups", []) if "rowsSpellProgression" in g), None)
    if not table:
        return ()
    return tuple(sorted((i for i, n in enumerate(table["rowsSpellProgression"][level - 1], 1)
                         for _ in range(n)), reverse=True))


def budget(cls, level, repeat):
    pool = slots(cls, level)
    # Pair actual slots, including cross-level upcasting. Each fight gets the
    # lower of each pair. All casts listed in one itinerary can be paid together.
    return pool[1::2] if repeat else pool


@lru_cache(None)
def targets():
    groups = defaultdict(list)
    for m in read("bestiary/bestiary-xmm.json")["monster"]:
        if m["source"] == "XMM":
            cr = m["cr"]
            groups[cr["cr"] if isinstance(cr, dict) else cr].append(m)
    result = {}
    for level, ref in LEVEL_REFERENCES.items():
        for lane in LANES:
            cr = ref.cr_for_category(lane)
            mons = groups[cr]
            ac = [m["ac"][0] for m in mons]
            result[level, lane] = dict(cr=cr, count=ref.targets_for_category(lane),
                hp=median(m["hp"]["average"] for m in mons),
                ac=median(v["ac"] if isinstance(v, dict) else v for v in ac),
                saves={a:median(int(m.get("save", {}).get(a, (m[a]-10)//2)) for m in mons)
                       for a in ("str","dex","con","int","wis","cha")}, sample=len(mons))
    return result


def dice(n, sides, minimum=1):
    return [[n, sides, minimum]] if n > 0 else []


def attack(d, flat, bonus, **kw):
    return dict(kind="attack", dice=d, flat=flat, bonus=bonus, **kw)


def save(d, dc, stat, *, half=True, **kw):
    return dict(kind="save", dice=d, dc=dc, stat=stat, half=half, **kw)


def auto(d, flat=0, **kw):
    return dict(kind="auto", dice=d, flat=flat, **kw)


def repeated(seq):
    return [list(seq) for _ in range(3)]


@dataclass(frozen=True)
class Access:
    # equipment 0=character, 1=one tier item, 2=extreme kit;
    # allies 0, 1 or 2 same-level spellcasters. spend authorizes encounter expenditure.
    spend: int = 0
    build: int = 0
    gear: int = 0
    allies: int = 0
    special: int = 0


@dataclass
class Route:
    name: str
    turns: list
    access: Access = field(default_factory=Access)
    reach: int = 5
    ledger: str = ""
    loadout: str = ""
    boon: bool = True
    conc: bool = False
    occupied: float = 1.0  # own main actions spent per measured round on an area effect
    portable_area: bool = False  # this area effect travels unchanged with race/origin
    deploy: str = field(default="", repr=False)  # long preparation state, distinct from a round's warning
    unit_opportunity: float | None = field(default=None, repr=False)  # HP of an independent unit's forgone action
    conditions: str = field(default="",repr=False)  # map and fixed-source eligibility must survive actor combinations
    # Attack buffs can only be attached to a physically identified weapon.
    def variant(self, **kw):
        return replace(self, **kw)
