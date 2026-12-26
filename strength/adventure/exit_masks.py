"""One identity at each endpoint. Exiting the blast area and crossing the return gate have different witnesses."""

from collections import Counter
from contextlib import contextmanager
from unittest.mock import patch

from strength.adventure import choice_giant
from strength.adventure.chain_catalog import require


def bits(ids):
    value = 0
    for i in ids:
        require(
            type(i) is int and 0 <= i < 4 and not (value & (1 << i)), "party membership"
        )
        value |= 1 << i
    return value


def census(g, stats):
    out = bits(g.out)
    dead = bits(p.i for p in g.party if p.life.dead)
    stable = bits(p.i for p in g.party if p.life.stable)
    conscious = bits(p.i for p in g.party if p.hp > 0)
    absent = bits(g.absent)
    require(
        not out & absent and not (stable & conscious or (stable | conscious) & dead),
        "contradictory state",
    )
    portal = 0
    if stats["delivered"]:
        portal = bits(p.i for p in g.party if p.awake) if stats["arrived"] else out
    safe = out & (conscious | stable)
    require(
        portal.bit_count() == stats["crossed"]
        and not portal & ~safe
        and dead.bit_count() == stats["dead"]
        and not out & ~(dead | safe),
        "unverified exit",
    )
    return [out, conscious, stable, dead, portal, absent]


def verify(state, slot, x):
    require(
        type(slot) is int
        and 0 <= slot <= 3
        and len(state) == 6
        and all(type(n) is int and 0 <= n <= 15 for n in state),
        "invalid party masks",
    )
    out, hp, stable, dead, portal, absent = state
    safe = out & (hp | stable)
    require(
        not hp & stable
        and not (hp | stable) & dead
        and not out & absent
        and not portal & ~safe
        and not out & ~(dead | safe)
        and not absent & ~dead
        and bool(out & (1 << slot)) == bool(x["heroOut"])
        and bool(dead & (1 << slot)) == bool(x["heroDead"])
        and dead.bit_count() == x["dead"]
        and portal.bit_count() == x["crossed"]
        and bool(portal) == bool(x["delivered"]),
        "lost or double-counted party member",
    )
    return Counter(
        selfSafe=bool(safe & (1 << slot)) * 1,
        friends=(safe & ~(1 << slot)).bit_count(),
        dead=dead.bit_count(),
        open=4 - (safe | dead).bit_count(),
        crossed=portal.bit_count(),
        selfCrossed=int(bool(portal & (1 << slot))),
        friendsCrossed=(portal & ~(1 << slot)).bit_count(),
    )


@contextmanager
def collect():
    current = choice_giant.finish
    seen = []

    def record(g):
        z = current(g)
        stats = dict(zip(choice_giant.METRICS, z, strict=True))
        seen.append([g.condition, census(g, stats)])
        return z

    with patch.object(choice_giant, "finish", record):
        yield seen
