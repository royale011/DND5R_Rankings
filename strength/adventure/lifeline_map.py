"""Visible positions only. Reserve enough space for every actual passenger."""

from dataclasses import dataclass
from functools import lru_cache
from heapq import heappop, heappush

from .chain_catalog import require
from .fort_map import between, cells, gap, neighbours, ray, travel
from .timely_aid import movement
from .watch_trail import TRACK


@dataclass(frozen=True)
class Leg:
    path: tuple
    cost: int
    end: int
    crossing: bool
    escort: tuple

    @property
    def route(self):
        return self.path, self.cost, self.end


@lru_cache(110000)
def view(mode, a, n, b, m, limit):
    return any(
        gap(mode, u, v) <= limit and ray(u, v, TRACK) is not None for u in cells(a, n) for v in cells(b, m)
    )


@lru_cache(2048)
def footprint(mode, point, size):
    return frozenset(t for t in TRACK if view(mode, t, 1, point, size, 10))


def covered(g, a, party):
    return all(g.sight_at(a, 1, q.pos, q.size, 10) for q in party)


def search(g, observer, reader, party, volunteers, *, future=False):
    """An option for this turn or a conservative estimate of an ally's next.

    A caster who has to walk is not a promise of rescue. Minimize exposure
    before comparing distance. A route never sees through an occupied wall.
    """
    require(g.floor == TRACK and reader.size == 1, "not the low trail")
    budget = movement(reader, not future)
    phase = 0 if future else reader.parity
    # The active reader travels with their gathering point.
    team = tuple(t for t in party if t is not reader)
    start = reader.pos

    valid = TRACK.intersection(*(footprint(g.mode, h.pos, h.size) for h in team))
    if not valid:
        return None
    volunteers = tuple(h for h in volunteers if not valid.isdisjoint(footprint(g.mode, h.pos, h.size)))

    def at(point):
        return tuple(h.i for h in volunteers if g.sight_at(point, 1, h.pos, h.size, 10))

    if covered(g, start, team):
        local = at(start)
        if len(local) == len(volunteers) or budget < 5:
            return Leg((start,), 0, phase, False, local)
    elif budget < 5 or any(between(g.mode, start, 1, t.pos, t.size) > budget + 15 for t in team):
        return None
    visible = [
        u for u in g.present() if u is not reader and g.sight(observer, u, 120) and g.sight(reader, u, 120)
    ]
    occupied = {c for u in visible for c in u.tiles}
    candidates = valid - occupied
    if not candidates:
        return None
    attainable = max(len(at(c)) for c in candidates) if volunteers else 0
    if start in candidates and len(at(start)) == attainable:
        return Leg((start,), 0, phase, False, at(start))
    foes = [u for u in visible if not u.card]
    blocked = {c for u in foes for c in u.tiles}
    queue = [(False, 0, start, phase, (start,))]
    costs = {(start, phase, False): 0}
    best = None
    rank = None
    while queue:
        risk, spent, pos, parity, path = heappop(queue)
        if costs[pos, parity, risk] != spent:
            continue
        if pos not in occupied and pos in valid:
            group = at(pos)
            # Do not add exposure just to collect another passenger. A
            # comparison accepting that cost has to be explicit.
            order = (risk, -len(group), spent, path)
            if rank is None or order < rank:
                rank = order
                best = Leg(path, spent, parity, risk, group)
                if len(group) == attainable:
                    break
        if spent + 5 > budget or (rank and risk and not rank[0]):
            continue
        for t, _, _, sweep in neighbours(pos, 1, g.floor):
            if not blocked.isdisjoint(sweep) or not g.sight_at(start, 1, t, 1, budget):
                continue
            if observer is not reader and not g.sight_at(observer.pos, 1, t, 1, 120):
                continue
            dc, last = travel(g.mode, (pos, t), 1, parity, floor=g.floor)
            v = spent + dc
            if v > budget:
                continue
            hazard = risk or any(
                u.awake
                and g.sight_at(u.pos, u.size, pos, 1, u.reach)
                and between(g.mode, t, 1, u.pos, u.size) > u.reach
                for u in foes
            )
            if v < costs.get((t, last, hazard), budget + 1):
                costs[t, last, hazard] = v
                heappush(queue, (hazard, v, t, last, path + (t,)))
    if best:
        require(travel(g.mode, best.path, 1, phase, floor=g.floor) == (best.cost, best.end), "uncosted route")
    return best
