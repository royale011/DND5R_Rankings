"""Triboar stress only. Fire is added after combat, never supplied to the original decisions."""

from functools import lru_cache
from hashlib import sha256

from .chain_catalog import require
from .raiders_recovery import squares
from .validation import encode

MODES = ("local", "gust10", "gust30")
WIND = dict(zip(MODES, (0, 10, 30), strict=True))
ORIGINS = {"western-tent": (-62.5, 2.5), "eastern-tent": (62.5, 2.5)}


def roll(seed, who, event, index, size):
    # Same ambient draw per encounter, participant and tick across all arms.
    word = int.from_bytes(
        sha256(encode(["triboar-fire-v1", seed, who, event, index])).digest()[:4],
        "little",
    )
    return 1 + word * size // 2**32


def scheduled(seed, mode, now, tents):
    require(mode in MODES, "unregistered wind")
    active = []
    for t in tents:
        require(
            t["id"] in ORIGINS
            and tuple(t["xy"]) == ORIGINS[t["id"]]
            and t["width"] == 10,
            "wrong tent",
        )
        if t["burning"] and t["hp"] > 0:
            active.append(t["id"])
    return front(seed, mode, now, tuple(sorted(active)))


@lru_cache(512)
def front(seed, mode, now, active):
    minutes = WIND[mode]
    if not minutes:
        return {}, ()
    heat = {}
    traces = []
    for name in active:
        x, y = ORIGINS[name]
        inward = 1 if x < 0 else -1
        # Additional fuel in a 60-foot strip on each side is an authored
        # condition. No opening position or future victim enters this order.
        start = [(0, 0), (1, 0), (0, 1), (1, 1)]
        following = [(a, b) for b in range(22) for a in range(6) if (a, b) not in start]
        order = start + following
        ground = set()
        draws = [4] + [roll(seed, name, "growth", m, 4) for m in range(1, minutes + 1)]
        tail = roll(seed, name, "burnout", 0, 10)
        expires = now + 60 * (minutes + tail)
        i = 0
        for m, count in enumerate(draws):
            for _ in range(count):
                a, b = order[i]
                require(
                    not i or (a - 1, b) in ground or (a, b - 1) in ground,
                    "disconnected front",
                )
                ground.add((a, b))
                for p in squares((x + inward * 10 * a, y - 10 * b), 10):
                    require(
                        p not in heat and p[1] > -240, "crossed evacuation boundary"
                    )
                    heat[p] = (now + m * 60, expires)
                i += 1
        traces.append((name, draws[1:], tail, expires))
    return heat, tuple(traces)


def exposure(seed, who, cap, contact, expires, first):
    """Cost of waiting without any outside help. Never turn an interrupted
    recovery alone into a death. Model the start of each actual turn."""
    require(
        cap > 0 and contact <= first < contact + 6 and expires > first,
        "unbounded exposure",
    )
    hp = fail = success = 0
    burning = False
    stable = True
    turns = []
    for i in range(100):
        at = first + 6 * i
        if at >= expires:
            return "interrupted", turns
        # A start-of-turn save already due is resolved first. Burning from
        # this turn's first exposure was not present at the start.
        save = 0
        if not stable and not hp:
            save = roll(seed, who, "death", i, 20)
            if save == 20:
                hp = 1
                fail = success = 0
            elif save >= 10:
                success += 1
                if success >= 3:
                    stable = True
                    fail = success = 0
            else:
                fail += 2 if save == 1 else 1
        area = flame = 0
        killed = fail >= 3
        for n in (0, 1):
            if killed or (n == 1 and not burning):
                break
            if n == 0:
                amount = area = sum(
                    roll(seed, who, "inferno", i * 4 + j, 10) for j in range(4)
                )
            else:
                amount = flame = roll(seed, who, "burning", i, 4)
            if hp == 0:
                stable = False
                fail += 1
            killed = amount >= hp + cap or fail >= 3
            hp = max(0, hp - amount)
        turns.append([at, save, area, flame, fail, success, hp, int(killed)])
        if killed:
            return "dead", turns
        require(not hp, "unmodeled movement out of fire")
        burning = True
    raise ValueError("unresolved stress threshold")
