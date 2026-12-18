"""A Python expansion of the recorded JS per-swing dice; independent of the damage DP."""

from collections import Counter
from functools import lru_cache
from hashlib import sha256

from .decision_trials import table
from .field_profiles import require

MASK = (1 << 32) - 1
FIRST = 51763001
SIZE = 16384


@lru_cache(maxsize=65536)
def word(seed, round0, swing, label, j):
    raw = sha256(
        f"life/{seed}/{round0 * 6}/cleric/smash/{swing}/{label}/{j}/0".encode()
    ).digest()
    x = int.from_bytes(raw[:4], "little") or 1
    x = ((x ^ (x >> 16)) * 0x85EBCA6B) & MASK
    x = ((x ^ (x >> 13)) * 0xC2B2AE35) & MASK
    x = (x ^ (x >> 16)) or 1
    x ^= (x << 13) & MASK
    x ^= x >> 17
    return x ^ ((x << 5) & MASK)


def face(seed, t, j, tag, index, size):
    return 1 + word(seed, t, j, tag, index) * size // 2**32


def run(seed, rounds):
    # The first attack is on turn 3 (two turns left to hit), or turn
    # 1 (four turns). No action or protection is granted to real actors.
    damage = Counter()
    for t in range(4 - rounds, 4):
        for idx in [0, 1, 2, 6, 3, 4, 5] if t < 6 - rounds else [0, 1, 2, 6]:
            die = face(seed, t, idx, "aim", 0, 20)
            if die < 6:
                continue
            w = [word(seed, t, idx, "weapon", k) for k in range(2 if die == 20 else 1)]
            blade = sum(1 + u * 6 // 2**32 for u in w) + 5
            point = sum(1 + u * 8 // 2**32 for u in w) + 5
            if blade >= 10:
                damage["dual"] += blade
            if idx == 6:
                continue
            for name, value in (
                ("full", blade),
                ("rapier", point),
                ("duel", blade + 2),
                ("finesse", point + 2),
            ):
                if value >= 10:
                    damage[name] += value
    return {k for k, v in damage.items() if v >= 80}


def check():
    from .shelter_column import chance

    rows = [
        ["first", "n", "turns", "style", "success", "measured", "exact", "deviation"]
    ]
    for n in (2, 4):
        counts = Counter()
        for seed in range(FIRST, FIRST + SIZE):
            counts.update(run(seed, n))
        for name in ("full", "rapier", "dual", "duel", "finesse"):
            exact = float(
                chance(
                    "Fighter",
                    n,
                    rapier=name == "rapier",
                    style="neutral" if name in ("full", "rapier") else name,
                )
            )
            rate = counts[name] / SIZE
            require(abs(rate - exact) < 0.02, "damage distribution needs review")
            rows.append(
                [
                    FIRST,
                    SIZE,
                    n,
                    name,
                    counts[name],
                    f"{rate:.8f}",
                    f"{exact:.8f}",
                    f"{rate - exact:.8f}",
                ]
            )
    return table(rows)
