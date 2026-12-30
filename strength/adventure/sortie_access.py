"""An assembled kit, an actual user, a physical route and a paid handoff."""

from functools import lru_cache
from math import ceil

from . import burden_sheets
from .chain_catalog import require
from .field_challenges import Check, probability
from .fort_map import shortest

TOOL = "Thieves' Tools"
STANDARD = (
    "Artificer",
    "Barbarian",
    "Bard",
    "Cleric",
    "Druid",
    "Fighter",
    "Monk",
    "Paladin",
    "Ranger",
    "Rogue",
    "Sorcerer",
    "Warlock",
    "Wizard",
    "Ref",
)


@lru_cache(None)
def kit(cls):
    require(cls in STANDARD, "unsupported kit")
    data = burden_sheets.kit(cls, 13)
    held = any(k == TOOL and n > 0 for k, n, _ in data["items"])
    item = burden_sheets.item(TOOL)
    require((item["cp"], item["hundredths"]) == (2500, 100), "check price")
    return held, data["unissuedCp"], data["load100"], data["normal100"]


def lock(seat):
    # The DC belongs to the particular lock. The skill and the tool
    # are used together; no second proficiency or Jack bonus.
    trained = seat.tools or seat.actor["Tools"].trained
    pick = seat.actor["Sleight"]
    if not trained:
        return pick
    tool = seat.actor["Tools"]
    return Check(
        max(pick.modifier, tool.modifier) if pick.trained else tool.modifier,
        max(10 if seat.reliable else 1, tool.floor, pick.floor),
        pick.trained,
        True,
    )


def chance(check, n):
    require(1 <= n <= 10, "retry cap")
    return 1 - (1 - probability(check, 20)) ** n


def way(g, member, goal):
    if not member.awake or not member.active or member.speed <= 0:
        return None
    return shortest(
        g.mode,
        member.pos,
        1,
        goal,
        1,
        5,
        (),
        tuple(t for u in g.present() if u is not member for t in u.tiles),
        0,
        g.path_limit,
        floor=g.floor,
    )


def walk(g, member, route):
    require(route and route[0][0] == member.pos and member.awake, "missing walk")
    g.tick += ceil((route[1] + int(member.life.prone) * ceil(member.speed / 2)) / member.speed)
    member.life.prone = False
    member.pos = route[0][-1]


def unlock(g):
    if not g.room.gate.blocked:
        return True
    if not g.soldiers[0].hp or g.finished != "cleared":
        return False
    options = []
    for p in g.party[:4]:
        if not p.awake:
            continue
        path = way(g, p, (2, 8))
        if path is None:
            continue
        has = p.name in STANDARD and len(p.card.training) <= 1 and kit(p.name)[0]
        if has:
            test = lock(p.aid.hand.entry.seat)
            options.append((chance(test, 1), -path[1], -p.i, test, path))
    if not options:
        return False
    _, _, i, check, path = max(options)
    p = g.party[-i]
    walk(g, p, path)
    g.tick += 1  # Request removal of the barricade after the threats are gone.
    for j in range(10):
        g.tick += 1
        first = g.roll(f"return-lock/{p.i}/{j}")
        second = g.roll(f"return-lock-edge/{p.i}/{j}") if check.advantage else 0
        if max(first, second, check.floor) + check.modifier >= 20:
            g.room.gate.blocked = False
            g.room.gate.method = "keyway"
            g.open_passage()
            return True
    return False


def attempt(g, carrier):
    if carrier not in range(4) or carrier in g.departed_ids or not g.party[carrier].active:
        return None
    if not unlock(g):
        return None
    p = g.party[carrier]
    if not p.awake:
        # A body is a location, not an automatic transfer or a revival.
        routes = [
            (route[1], q.i, route) for q in g.party[:4] if q.i != carrier and (route := way(g, q, p.pos))
        ]
        if not routes:
            return None
        _, next_id, route = min(routes)
        p = g.party[next_id]
        walk(g, p, route)
        if not g.sight_at(p.pos, 1, g.party[carrier].pos, 1, 5):
            return None
        g.tick += 1
        g.record["stoneRecovered"] += 1
    route = way(g, p, g.party[g.boss].pos)
    if not route:
        return None
    walk(g, p, route)
    g.tick += 1
    if g.sight(p, g.party[g.boss], 5):
        g.record["recipient"] = p.i + 1
        return p
    return None
