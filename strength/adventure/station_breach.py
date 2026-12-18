"""S2: destruction, access and line of effect are different events."""

from collections import Counter
from dataclasses import dataclass, field
from fractions import Fraction as F
from functools import lru_cache

from .chain_catalog import require


@lru_cache(None)
def dice(count, faces):
    weights = Counter({0: 1})
    for _ in range(count):
        next_ = Counter()
        for v, n in weights.items():
            for d in range(1, faces + 1):
                next_[v + d] += n
        weights = next_
    return tuple((x, F(n, faces**count)) for x, n in sorted(weights.items()))


@lru_cache(None)
def hammer():
    # AC 17, +13 to hit. A natural 20 doubles the dice, then Siege
    # Monster doubles damage to the object. The object cannot be Prone.
    out = Counter({0: F(3, 20)})
    for n, chance in ((4, F(16, 20)), (8, F(1, 20))):
        for x, p in dice(n, 6):
            out[2 * (x + 7)] += chance * p
    require(sum(out.values()) == 1, "lost attack mass")
    return tuple(out.items())


@lru_cache(None)
def distribution(spell="full"):
    require(spell in ("full", "hammers", "single", "physicalOnly"), "unknown siege condition")
    result = {0: F(1)}
    steps = [hammer()]
    if spell != "single":
        steps.append(hammer())
    if spell in ("full", "physicalOnly"):
        steps.append([(v * (2 if spell == "full" else 1), p) for v, p in dice(7, 8)])
    for step in steps:
        nxt = Counter()
        for x, w in result.items():
            for y, p in step:
                nxt[x + y] += w * p
        result = nxt
    require(sum(result.values()) == 1, "incomplete turn")
    return tuple(sorted(result.items()))


@lru_cache(None)
def survival(hp, turns, mode):
    require(0 <= turns <= 10 and hp in (40, 80, 120), "unbound door")
    remaining = {hp: F(1)}
    for _ in range(turns):
        nxt = Counter()
        for h, p in remaining.items():
            for x, w in distribution(mode):
                if x >= h:
                    break
                nxt[h - x] += p * w
        remaining = nxt
    return sum(remaining.values(), F())


def exact_rows():
    rows = []
    for hp in (40, 80, 120):
        for mode in ("full", "hammers", "single", "physicalOnly"):
            first = 1 - survival(hp, 1, mode)
            only = 1 - survival(hp, 1, "hammers" if mode != "single" else "single")
            free = 1 - survival(hp, 1, "single")
            rows.append(
                {
                    "hp": hp,
                    "plan": mode,
                    "first": float(first),
                    "second": float(1 - survival(hp, 2, mode)),
                    "third": float(1 - survival(hp, 3, mode)),
                    "firstHammer": float(free),
                    "secondHammer": float(only - free),
                    "spell": float(first - only),
                    "fraction": str(first),
                }
            )
    return rows


@dataclass
class Barrier:
    maximum: int
    hp: int = field(init=False)
    blocked: bool = True
    breached: int | None = None
    method: str | None = None

    def __post_init__(self):
        require(self.maximum in (40, 80, 120), "invalid doors")
        self.hp = self.maximum

    def apply(self, damage, turn, method):
        require(self.hp and damage >= 0 and turn > 0, "strike after destruction")
        self.hp = max(0, self.hp - damage)
        if not self.hp:
            self.breached = turn
            self.method = method
            self.blocked = False

    def blow(self, dice, turn, slot):
        key = f"siege/{turn}/hammer/{slot}"
        d = dice.d(key + "/hit")
        v = 2 * (7 + dice.damage(key + "/dmg", 8 if d == 20 else 4, 6)) if d >= 4 else 0
        self.apply(v, turn, "hammer" + str(slot))
        return v

    def shatter(self, dice, turn, *, stopped=False):
        amount = 0 if stopped else 2 * dice.damage(f"siege/{turn}/shatter", 7, 8)
        self.apply(amount, turn, "shatter")
        return amount


def passage(*, visible, distance, solid, thickness, width, height, free, occupied=False):
    # Check a single layer of eligible material and a clear exit; the floor
    # below and the exact location of a hidden trapdoor are not inferred.
    require(distance >= 0 and thickness > 0 and 0 < width <= 5 and 0 < height <= 8, "passage bounds")
    valid = visible and distance <= 30 and solid in ("wood", "plaster", "stone") and thickness <= 20
    transit = bool(valid and width == 5 and height == 8 and free and not occupied)
    return {
        "castReachable": bool(visible and distance <= 30 and solid in ("wood", "plaster", "stone")),
        "through": bool(valid),
        "largeMayPass": transit,
        "extraFeet": thickness if transit else None,
    }
