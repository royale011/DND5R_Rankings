"""Pay movement to a legal end square. Validate each turn against both distance routines."""

from collections import namedtuple
from functools import lru_cache
from heapq import heappop, heappush
from itertools import pairwise
from math import ceil

from . import sortie_board as board
from .chain_catalog import require
from .fort_map import neighbours, travel
from .grid_policy import consistent
from .lifeline_grid import feet

Trip = namedtuple("Trip", "turns feet end")


@lru_cache(32768)
def find(mode, floor, start, speed, prone, occupied, goal, exact=False):
    # Fixed positions during the walk. A creature may pass a friendly square,
    # but cannot use it as a stopping point even between two rounds.
    def close(pt):
        if exact:
            return pt == goal and pt not in occupied
        return pt not in occupied and board.sight(mode, pt, 1, goal, 1, 5, floor)

    if close(start):
        return Trip(0, 0, start)
    if speed < 5:
        return None
    rise = ceil(speed / 2) if prone else 0
    heap = [(1, rise, 0, start, 0, ((start,),))]
    best = {}
    while heap:
        turn, spent, cost, t, phase, path = heappop(heap)
        if (t, phase, spent) in best:
            continue
        best[t, phase, spent] = turn
        if close(t):
            actual = 0
            for j, part in enumerate(path):
                used, _ = travel(mode, part, floor=floor)
                consistent(
                    used + (rise if not j else 0) <= speed and part[-1] not in occupied,
                    "illegal stopping point",
                )
                actual += used
                for a, b in pairwise(part):
                    consistent(feet(mode, a, b) == 5 and board.path(a, b, floor) is not None, "inside a wall")
            consistent(actual == cost and feet(mode, t, goal) <= 5 and len(path) == turn, "last step")
            return Trip(turn, cost, t)
        if spent and t not in occupied:
            heappush(heap, (turn + 1, 0, cost, t, 0, path + ((t,),)))
        for dest, diag, rough, _ in neighbours(t, 1, floor):
            alt = diag and mode == "alternating"
            value = 5 * (1 + rough + int(alt and phase))
            if spent + value > speed or (dest == goal and not exact) or board.path(t, dest, floor) is None:
                continue
            # Passing a friendly space costs the usual movement. Keep the
            # phase of alternating diagonals for this turn only.
            pos = path[:-1] + (path[-1] + (dest,),)
            if (dest, phase ^ int(alt), spent + value) not in best:
                heappush(heap, (turn, spent + value, cost + value, dest, phase ^ int(alt), pos))
    return None


def route(g, p, goal):
    if not (p.active and p.awake and p.can_move):
        return None
    used = frozenset(t for q in g.present() if q is not p for t in q.tiles) | frozenset(g.civilians)
    require(p.pos in g.floor and goal in g.floor and p.pos not in used, "invalid starting place")
    return find(g.mode, g.floor, p.pos, p.speed, p.life.prone, used, goal)


def go(g, p, trip):
    require(p.awake and p.active and trip is not None, "no present traveller")
    p.pos = trip.end
    g.tick += trip.turns
    if trip.turns:
        p.life.prone = False
    g.audit()


def first(g, people, goal):
    options = [(trip.turns, trip.feet, p.i, trip) for p in people if (trip := route(g, p, goal)) is not None]
    if options:
        *_, i, trip = min(options)
        return g.party[i], trip
    return None


def watch(g, events):
    # Access is a feasibility test, not an instruction to move a guard before
    # resolving the scene. A complete round trip is separately budgeted per
    # patient so the same responder cannot cover simultaneous trips for free.
    budget = {}
    for i in sorted(events):
        patient = g.party[i]
        pick = first(g, g.party, patient.pos)
        if not pick:
            return None
        q, there = pick
        occupied = frozenset(t for u in g.present() if u is not q for t in u.tiles) | frozenset(g.civilians)
        # The reverse route can cost more on rubble. Return to the actual post.
        if there.turns:
            back = find(g.mode, g.floor, there.end, q.speed, False, occupied, q.pos, True)
            if back is None:
                return None
            length = there.turns + back.turns
        else:
            length = 0
        budget[q.i] = budget.get(q.i, 0) + length + 1
    return budget
