"""Two common damage rolls, separate saves. A local check, not a forecast of the whole combat."""

from collections import Counter
from fractions import Fraction as F
from functools import lru_cache

from .chain_catalog import read, require


@lru_cache(None)
def fire(n):
    dist = {0: 1}
    for _ in range(n):
        r = Counter()
        for a, m in dist.items():
            for z in range(1, 7):
                r[a + z] += m
        dist = r
    require(sum(dist.values()) == 6**n, "lost dice")
    return tuple(dist.items())


@lru_cache(None)
def withstand(damage):
    # 5 + the damage, with CON +3. No automatic success on a saving throw.
    return F(sum(1 for i in range(1, 21) if i + 3 >= 5 + damage), 20)


def last(hp, damage):
    return F(1) if hp > damage else withstand(damage)


def benchmark(disadvantage):
    guardian = read("bestiary/bestiary-tftyp.json", "/monster/13")
    require(
        guardian["name"] == "Dread Warrior"
        and guardian["hp"]["average"] == 37
        and guardian["dex"] == 11
        and guardian["con"] == 16
        and not set(guardian["save"]) & {"dex", "con"},
        "changed guard",
    )
    save = F(4, 20) ** (2 if disadvantage else 1)
    all_dead = F(0)
    one = F(0)
    for x, a in fire(9):
        for y, b in fire(10):
            p = F(0)
            for first, u in ((x, 1 - save), (x // 2, save)):
                remaining = max(1, 37 - first)
                alive = last(37, first)
                if not alive:
                    continue
                p += (
                    u
                    * alive
                    * ((1 - save) * last(remaining, y) + save * last(remaining, y // 2))
                )
            one += a * b * p
            all_dead += a * b * (1 - p) ** 4
    return {
        "disadvantage": int(disadvantage),
        "one": str(one / (6**19)),
        "allDead": str(all_dead / (6**19)),
    }
