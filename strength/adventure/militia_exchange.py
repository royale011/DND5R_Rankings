"""One observed assault after the guide's opening shot. Not a whole battle.

The dancer rushes the shielded Guard. Resolve the four attacks on that
one target until down. Other attackers' later turns are outside this window.
"""

from collections import Counter, defaultdict
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
from typing import NamedTuple

from .chain_catalog import require
from .pyarados import intervene
from .social_actions import flags

GUARD = 1


class Watch(NamedTuple):
    wisdom: int
    bonus: int
    cure: int


def watches(team):
    def ready(h):
        slots = next((n for n, count in enumerate(h.slots, 1) if n >= 2 and count), 0)
        if h.pact:
            slots = min(slots or 5, 5)
        return slots if h.knows("Lesser Restoration") else 0

    require(
        team[1].cls == "Guard" and team[1].hp == 109 and team[1].armor == 18 and team[2].cls == "Guide",
        "changed standard companions",
    )
    require(intervene("Guide").fired, "no intervention")
    return tuple(Watch(h.entry.seat.wis_save - h.aura, h.aura, ready(h)) for h in team)


def saves(mod):
    return F(min(20, max(0, 3 + mod)), 20)  # DC 18. A saving throw, not a trained skill check.


@lru_cache(None)
def dice(n):
    counts = Counter({0: 1})
    for _ in range(n):
        new = Counter()
        for x, c in counts.items():
            for face in range(1, 9):
                new[x + face] += c
        counts = new
    return counts


@lru_cache(None)
def assault(paralyzed, reach):
    """Exact distribution after four +11 scything claws against AC 18."""
    require(reach in (5, 10), "attack out of reach")
    flags(paralyzed)
    rolls = Counter(max(x) for x in product(range(1, 21), repeat=1 + int(paralyzed)))
    common = 8**6
    attack = Counter()
    for roll, c in rolls.items():
        if roll < 7:
            attack[0] += c * common
            continue
        n = 6 if roll == 20 or (paralyzed and reach == 5) else 3
        for x, mass in dice(n).items():
            attack[x + 6] += c * mass * 8 ** (6 - n)
    scale = 20 ** (1 + int(paralyzed)) * common
    hp = Counter({109: 1})
    for _ in range(4):
        next_hp = Counter()
        for h, v in hp.items():
            if not h:
                next_hp[0] += v * scale
            else:
                for d, m in attack.items():
                    next_hp[max(h - d, 0)] += v * m
        hp = next_hp
    require(sum(hp.values()) == scale**4, "attack mass")
    return F(hp[0], scale**4), F(sum(k * v for k, v in hp.items()), scale**4)


def modifiers(group, links, disabled):
    # Aura ceases while the owner is incapacitated, including on their own repeat save.
    return tuple(
        w.wisdom
        + max(
            (v.bonus for j, v in enumerate(group) if not (disabled >> j) & 1 and links[i][j] <= 10), default=0
        )
        for i, w in enumerate(group)
    )


@lru_cache(None)
def dance(group, dist, links, owner_first=False):
    """Simultaneous saves use the starting aura. Also check resolving the owner first."""
    values = modifiers(group, links, 0)
    require(sum(w.bonus > 0 for w in group) <= 1, "check aura order")
    indices = sorted(range(4), key=lambda i: -group[i].bonus)
    result = {0: F(1)}
    for i in indices:
        if dist[i] > 20:
            continue
        nxt = defaultdict(F)
        for mask, w in result.items():
            valid = modifiers(group, links, mask) if owner_first else values
            p = saves(valid[i])
            if p:
                nxt[mask] += w * p
            if p < 1:
                nxt[mask | 1 << i] += w * (1 - p)
        result = dict(nxt)
    require(sum(result.values()) == 1, "lost paralysis branch")
    return tuple(result.items())


@lru_cache(None)
def response(group, links, order, mask, down, permit):
    """One following turn per ally, holding other combat fixed. Never choose by a future roll.

    A conscious adjacent helper uses one prepared bonus-action cure, prioritizing
    the front line and then a comrade whose turn is still ahead. A late cure
    cannot restore an action that was already lost.
    """
    require(tuple(sorted(order)) == (0, 1, 2, 3), "wrong initiative")
    dead_slot = (1 << GUARD) if down else 0
    active = {mask & ~dead_slot: F(1)}
    actions = payments = slot = front = F()
    for index, i in enumerate(order):
        if dead_slot >> i & 1:
            continue
        nxt = defaultdict(F)
        for disabled, w in active.items():
            if disabled >> i & 1:
                # The incapacitated actor misses this action regardless of the save.
                p = saves(modifiers(group, links, disabled | dead_slot)[i])
                if p:
                    nxt[disabled ^ (1 << i)] += p * w
                if p < 1:
                    nxt[disabled] += (1 - p) * w
                continue
            actions += w
            if i == GUARD:
                front += w
            if permit and group[i].cure:
                possible = [j for j in order if disabled >> j & 1 and links[i][j] <= 5]
                if possible:
                    j = min(possible, key=lambda j: (j != GUARD, j not in order[index + 1 :], order.index(j)))
                    disabled ^= 1 << j
                    payments += w
                    slot += w * group[i].cure
            nxt[disabled] += w
        active = nxt
    require(sum(active.values()) == 1, "lost recovery branch")
    return actions, front, payments, slot, sum(k.bit_count() * v for k, v in active.items())


@lru_cache(None)
def exchange(group, dist, links, order, first, permit, owner_first):
    require(dist[GUARD] in (5, 10), "wrong reach")
    flags(first, permit, owner_first)
    out = Counter()
    for mask, w in dance(group, dist, links, owner_first):
        frozen = bool(mask >> GUARD & 1)
        down, hp = assault(first and frozen, dist[GUARD])
        out["allFrozen"] += w * (mask == 15)
        out["guardFrozen"] += w * frozen
        out["frozen"] += w * mask.bit_count()
        out["down"] += w * down
        out["remainingHP"] += w * hp
        for hurt, mass in ((False, w * (1 - down)), (True, w * down)):
            if not mass:
                continue
            values = response(group, links, order, mask, hurt, permit)
            for key, v in zip(
                ("actions", "guardTurn", "cures", "slotLevels", "stillFrozen"), values, strict=True
            ):
                out[key] += mass * v
    return dict(out)


def run(team, placement, *, order=(0, 1, 2, 3), first=False, permit=True, owner_first=False):
    return exchange(
        watches(team),
        tuple(placement["distances"]),
        tuple(map(tuple, placement["links"])),
        order,
        first,
        permit,
        owner_first,
    )
