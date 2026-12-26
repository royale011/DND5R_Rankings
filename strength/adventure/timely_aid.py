"""AUD. Price a first recovery, with a real movement budget, before committing."""

from dataclasses import dataclass
from heapq import heappop, heappush

from .chain_catalog import require
from .fort_map import between, neighbours, travel
from .roles_loadout import uses
from .secure_cases import Reserve
from .secure_portal import TELEPORT


@dataclass(frozen=True)
class Aid:
    kind: str
    path: tuple
    risk: bool

    @property
    def distance(self):
        return self.path[1]


def methods(p, *, current, main, bonus):
    """Candidates for restoring HP, not just preventing a failed save.

    Neither a slot spent as a reaction on this turn nor a used bonus
    action on the previous turn removes the next regular turn's budget.
    """
    if not p.awake:
        return
    if main and uses(p, "Mercy") and p.stock["focus"]:
        yield "hands", 5
    if bonus and p.stock["lay"]:
        yield "lay", 5
    if p.rage or p.silenced:
        return
    pool = p.slots
    if isinstance(p, Reserve) and TELEPORT in p.available:
        pool = pool[:6]
    if current and p.spent:
        pool = ()
    if (
        bonus
        and p.aid.heal is not None
        and (p.stock["slotless"] or "Healing Word" in p.available and any(pool))
    ):
        yield "word", 60
    if main and "Cure Wounds" in p.available and any(pool):
        yield "touch", 5
    if main and "Heal" in p.available and any(pool[5:]):
        yield "heal", 60
    if bonus and p.aid.mass is not None and "Mass Healing Word" in p.available and any(pool[2:]):
        yield "mass", 60


def movement(p, current):
    if not p.can_move:
        return 0
    if current:
        return p.move
    speed = max(0, p.speed - 5 * p.hindered - 10 * (p.chill is not None))
    if p.slow is not None:
        speed //= 2
    return speed - speed // 2 if p.life.prone else speed


def approach(g, p, q, reach, watcher, steps, parity):
    """Paths over visible ground. Avoid leaving observed enemy reach when possible."""
    if g.sight(p, q, reach):
        return ((p.pos,), 0, parity), False
    if steps < 5 or g.dist(p, q) > steps + reach + 5:
        return None
    # Don't promise passage through an enemy, even a temporarily disabled
    # one. Real movement can still be interrupted. Allies may be crossed.
    seen = [u for u in g.present() if u is not p and g.sight(watcher, u) and g.sight(p, u)]
    blocked = {t for u in seen if not u.card for t in u.tiles}
    reserved = {u.pos for u in seen if u.card} | {t for t in g.civilians if g.sight_at(p.pos, 1, t, 1, steps)}
    threat = [u for u in seen if not u.card and u.awake]
    queue = [(False, 0, p.pos, parity, (p.pos,))]
    costs = {(p.pos, parity, False): 0}
    while queue:
        risk, cost, at, phase, path = heappop(queue)
        if cost != costs[at, phase, risk]:
            continue
        if at not in reserved and g.sight_at(at, 1, q.pos, 1, reach):
            require(
                travel(g.mode, path, 1, parity, floor=g.floor) == (cost, phase), "incorrect rescue distance"
            )
            return (path, cost, phase), risk
        if cost + 5 > steps or between(g.mode, at, 1, q.pos, 1) > steps - cost + reach + 5:
            continue
        for dest, _, _, crossed in neighbours(at, 1, g.floor):
            if (
                not blocked.isdisjoint(crossed)
                or not g.sight_at(p.pos, 1, dest, 1, steps)
                or (watcher is not p and not g.sight_at(watcher.pos, 1, dest, 1, 120))
            ):
                continue
            dc, k = travel(g.mode, (at, dest), 1, phase, floor=g.floor)
            amount = cost + dc
            if amount > steps:
                continue
            danger = risk or any(
                between(g.mode, at, 1, u.pos, u.size) <= u.reach < between(g.mode, dest, 1, u.pos, u.size)
                and g.sight_at(u.pos, u.size, at, 1, u.reach)
                for u in threat
            )
            if amount < costs.get((dest, k, danger), steps + 1):
                costs[dest, k, danger] = amount
                heappush(queue, (danger, amount, dest, k, path + (dest,)))
    return None


def plan(g, p, q, watcher, *, current, main=True, bonus=True):
    if (
        not p.awake
        or q.hp
        or q.life.dead
        or not g.sight(p, q)
        or not g.sight(watcher, p, 120)
        or not g.sight(watcher, q, 120)
    ):
        return None
    options = list(methods(p, current=current, main=main, bonus=bonus))
    for key, reach in options:
        if g.sight(p, q, reach):
            return Aid(key, ((p.pos,), 0, p.parity if current else 0), False)
    # A longer reach takes precedence when both techniques require a move.
    tried = set()
    for key, reach in sorted(options, key=lambda t: -t[1]):
        if reach in tried:
            continue
        tried.add(reach)
        choice = approach(g, p, q, reach, watcher, movement(p, current), p.parity if current else 0)
        if choice:
            return Aid(key, *choice)
    return None


def remedy(g, p, q):
    """Try the planned approach. Pay only on the actor's own turn, at the destination."""
    candidate = plan(g, p, q, p, current=True, main=p.main, bonus=p.bonus)
    if not candidate:
        return False
    if candidate.distance:
        g.logbook["walkForAid"] += 1
        g.walk(p, candidate.path)
        if not p.awake:
            g.logbook["failedApproach"] += 1
            return True
        candidate = plan(g, p, q, p, current=True, main=p.main, bonus=p.bonus)
        if not candidate or candidate.distance:
            g.logbook["failedApproach"] += 1
            return False
    if candidate.kind == "mass":
        # Up to six includes a single visible ally.
        rank = g.cast(p, "Mass Healing Word", 3, "mass")
        require(rank, "unpaid mass healing")
        p.bonus = False
        if rank > 0:
            amount = g.total("mass", rank - 1, 4) + p.aid.mass
            allies = [h for h in g.party if h is not q and not h.hp and g.sight(p, h, 60)]
            for h in [q, *allies[:5]]:
                g.heal(p, h, amount, "mass")
    else:
        require(g.aid_one(p, q), "no paid handoff")
    if not q.hp:
        g.logbook["interruptedAid"] += 1
    return True
