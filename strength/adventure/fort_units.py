"""The same bodies and resources persist across the station."""

from dataclasses import dataclass
from functools import lru_cache

from .burden_sheets import kit as equipment
from .chain_catalog import read, require
from .fort_cards import Combatant, arm
from .fort_map import cells
from .militia_replay import draw
from .rescue_targets import Casualty
from .station_cards import Kit
from .station_events import START_HP
from .trail_cards import Supply

DANCER = "abveku"
MONSTERS = {
    DANCER: 0,
    "marilith-a": 292,
    "glabrezu-a": 207,
    "glabrezu-b": 207,
    "marilith-b": 292,
    "rendelith": 2,
    "Garos": 63,
    "Omina": 283,
}
KIND = ("str", "dex", "con", "int", "wis", "cha")
M = "marilith-a"
G = ("glabrezu-a", "glabrezu-b")
R = "rendelith"
ROOF = ("marilith-b", "Garos", "Omina")


def num(d):
    return 0 if not d else int(d)


@lru_cache(None)
def stats(key):
    book = "aud" if key in (R, DANCER) else "xmm"
    record = read(f"bestiary/bestiary-{book}.json", f"/monster/{MONSTERS[key]}")
    abilities = [(record[k] - 10) // 2 for k in KIND]
    saves = tuple(int(record.get("save", {}).get(k, x)) for k, x in zip(KIND, abilities, strict=True))
    return (
        record["name"],
        record["hp"]["average"],
        record["ac"][0],
        saves,
        record["size"][0] == "L",
        abilities[1] + (2 + (int(record["cr"]) - 1) // 4 if record.get("initiative") else 0),
    )


@lru_cache(None)
def helper(a):
    name = a.hand.cls
    guard = name == "Guard"
    mods = (3, 2, 3, 0, 1, 0) if guard else (1, 3, 2, 1, 2, 0)
    weapons = [arm(name, mods, r, 5 if guard else 0) for r in (0, 1)]
    return Combatant(
        Kit(Supply(a), mods[0], ()), mods, mods, (), name, 0, 3 if guard else 1, *weapons, (), ""
    )


def party(t, seed):
    hero, guard, guide, last = draw(t, seed)
    return hero, helper(guard), helper(guide), last


@lru_cache(None)
def ammo(name):
    if name in (
        "Guard",
        "Guide",
        "Ref",
        "Rogue",
        "Barbarian",
        "Fighter",
        "Monk",
        "Ranger",
        "Paladin",
        "Cleric",
        "Bard",
        "Warlock",
        "Artificer",
        "Wizard",
        "Druid",
        "Sorcerer",
    ):
        return {k: n for k, n, _ in equipment(name, 13)["items"]}
    return {}


@dataclass(frozen=True)
class Control:
    goal: str = "rescue"
    reaction: str = "wait"
    threat: str = "consequence"
    roof: str = "hole"
    stone: bool = True
    sight: str = "gate"
    clock: str = "together"
    foe_magic: bool = True
    prepared: bool = False
    ambush: bool = False
    move_stunned: bool = True
    march: int = 0
    approach: str = "lane"
    reserve_stuns: int = 2
    tactical: bool = True
    max_rounds: int = 40
    gap: int = 0
    contact: str = "intervention"
    alarm: int | None = None

    def __post_init__(self):
        require(
            self.goal in ("rescue", "court", "divide", "line")
            and self.reaction in ("wait", "always", "hall")
            and self.threat in ("consequence", "effect", "cast", "formation")
            and self.roof in ("hole", "stairs")
            and self.sight in ("gate", "unknown")
            and self.clock in ("together", "late")
            and self.contact in ("hall", "intervention")
            and self.gap >= 0
            and self.march in (0, 9, 17, 18, 22)
            and self.approach in ("lane", "west", "front")
            and self.reserve_stuns in (0, 1, 2)
            and 1 <= self.max_rounds <= 100,
            "unreviewed setting",
        )


class Body:
    def __init__(self, i, p, entry=None):
        self.i, self.pos, self.card = i, p, entry
        self.parry = 5 if i in (M, ROOF[0], DANCER) else 0
        self.reach = 10 if i in (*G, R, DANCER) else 5
        self.react = True
        self.bonus = True
        self.spent = False
        self.dodge = self.shield = False
        self.advantage = False
        self.hidden = False
        self.focus = None
        self.stun = None
        self.held = {}
        self.pinned = None
        self.weakened = None
        self.mark = None
        self.daze = 0
        self.ready = True
        self.active = True
        self.in_transit = False
        self.arrival = None
        self.move = self.pace = 0
        self.miss = None
        self.studied = None
        self.grant = None
        self.temp = 0
        self.rage = self.sorcery = 0
        self.relentless = 10
        self.dead_at = None
        self.death_ward = False
        self.entry_delay = 0
        self.blessed = None
        self.reserved = False
        self.used = []
        self.refilled = []
        self.burn = 0
        self.stood = 0
        self.silenced = False
        self.vanish = None
        self.stopped_by = None
        self.slow = self.chill = None
        self.hindered = self.sneak = self.stun_used = False
        self.parity = 0
        if entry is None:
            self.name, hp, self.ac, self.saves, large, self.init = stats(i)
            self.size = 2 if large else 1
            self.life = Casualty(hp, hp if i == DANCER else START_HP[i], False)
            self.speed = 50 if i == R else 40 if i != "Omina" else 30
            self.slots = []
            self.slots0 = ()
            self.stock = {"stun": 1, "wall": 1, "blast": 2, "cone": 1, "magic": 3, "misty": 3, "javelin": 6}
            return
        self.size = 1
        self.aid = entry.kit.apply()
        h = self.aid.hand
        self.name = h.cls
        self.speed = h.entry.seat.speed
        self.life = Casualty(h.hp, h.hp, False, character=True)
        self.ac = h.armor
        self.saves = entry.saves
        self.init = h.dex + entry.kit.origin.boost
        self.slots = list(h.slots)
        if h.pact:
            self.slots.extend([0] * max(0, 5 - len(self.slots)))
            self.slots[4] += h.pact
        self.slots0 = tuple(self.slots)
        self.available = set(h.spells) | set(entry.spells)
        if entry.trick:
            self.available.add(entry.trick)
        fg = self.level("Fighter")
        q = self.level("Monk")
        self.aura = h.aura
        self.stock = {
            "flash": self.aid.flash,
            "lay": self.aid.pool,
            "slotless": int(self.aid.initiate),
            "surge": int(fg >= 2),
            "wind": (4 if fg >= 10 else 3 if fg >= 4 else 2) if fg else 0,
            "reroll": int(fg >= 9) + int(fg >= 13),
            "focus": q,
            "rage": 5 if self.level("Barbarian") >= 12 else 0,
            "smite": int(self.level("Paladin") >= 1),
            "innate": 2 if self.level("Sorcerer") else 0,
            "nine": 9 if h.nine_lives else 0,
            "fragments": self.aid.fragments,
            "leyline": int(self.aid.price == "leyline"),
        }
        self.stock["marks"] = 4 if self.level("Ranger") >= 9 else 2 if self.level("Ranger") else 0
        self.stock["inspire"] = max(1, entry.stats[5]) if self.level("Bard") else 0
        far = entry.far
        inv = ammo(self.name)
        if far:
            self.stock["ammo"] = (
                20 if "bow" in far.name.lower() or far.name in ("Musket", "Pistol") else inv.get(far.name, 1)
            )
            if (
                self.card.school not in ("Guard", "Guide")
                and len(self.card.training) > 1
                and far.name in ("Dart", "Javelin")
            ):
                self.stock["ammo"] = 1
        if self.level("Wizard") and "Mage Armor" in self.available and self.ac == 13 + h.dex:
            if not self.pay("Mage Armor", 1):
                self.ac = 10 + h.dex
            self.spent = False

    @property
    def hp(self):
        return self.life.hp

    @property
    def awake(self):
        return bool(self.hp and not self.stun and self.vanish is None and self.active)

    @property
    def can_move(self):
        return bool(self.hp and self.active and self.vanish is None and not self.busy)

    @property
    def impaired(self):
        # Stun and paralysis confer Advantage and force failed Str/Dex
        # saves. Incapacitation on its own does neither.
        return bool(self.stun and self.stun[0] in ("word", "ki", "Hold Monster", "wand", "dance"))

    @property
    def busy(self):
        return bool(
            self.held
            or self.pinned
            or self.stopped_by
            or self.stun
            and self.stun[0] in ("Hypnotic Pattern", "Hold Monster", "wand", "dance")
        )

    @property
    def tiles(self):
        return cells(self.pos, self.size)

    def level(self, c):
        return self.card.levels(c) if self.card else 0

    def slot(self, minimum, *, up=False):
        if self.spent:
            return 0
        valid = [i + 1 for i, v in enumerate(self.slots) if i + 1 >= minimum and v]
        return (max(valid) if up else min(valid)) if valid else 0

    def pay(self, key, minimum, *, up=False):
        if key not in self.available:
            return 0
        rank = self.slot(minimum, up=up)
        if rank:
            self.spent = True
            self.slots[rank - 1] -= 1
            self.used.append((key, rank))
        return rank

    def debit(self, key, n=1):
        require(n >= 1 and self.stock.get(key, 0) >= n, "unowned use: " + key)
        self.stock[key] -= n

    def reset(self):
        self.react = self.bonus = True
        self.shield = self.dodge = False

    def check(self):
        require(min(self.stock.values()) >= 0 and 0 <= self.hp <= self.life.maximum, "corrupt resource")
        if self.card:
            require(
                min([0, *self.slots]) == 0
                and sum(self.slots) + len(self.used) == sum(self.slots0) + len(self.refilled)
                and (
                    not self.refilled
                    or all(
                        0 <= count <= self.slots0[i]
                        and count + sum(k == i + 1 for _, k in self.used)
                        == self.slots0[i] + self.refilled.count(i + 1)
                        for i, count in enumerate(self.slots)
                    )
                ),
                "slot ledger",
            )
