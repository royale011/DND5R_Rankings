"""Reserve one Large ally. Movement through a friendly space is different from stopping there."""

import heapq
import itertools
from contextlib import contextmanager
from functools import lru_cache
from unittest.mock import patch

from strength.adventure import steed_rescue as original
from strength.adventure.chain_catalog import require
from strength.adventure.grid_policy import consistent

grid = original.cells
floor = original.trail.TRACK
START = original.REAR
AIR = original.AIR


@lru_cache(65536)
def route(mode, target, friends, others, returning):
    """Prioritize a round trip. If there is no way back, allow a legal adjacent stop."""
    require(
        mode in ("square", "alternating") and type(returning) is bool,
        "invalid grid or movement",
    )
    require(target in friends and friends.isdisjoint(others), "unclear occupancy")
    if not original.nav.view(
        mode, START, 2, target, 1, 60
    ) or not original.SHAPE.isdisjoint(friends | others):
        return None
    todo = [(0, START, 0, (START,))]
    best = {(START, 0): 0}
    first = None
    while todo:
        cost, here, phase, points = heapq.heappop(todo)
        if best[here, phase] != cost:
            continue
        squares = set(grid.cells(here, 2))
        if squares.isdisjoint(friends | others) and original.nav.view(
            mode, here, 2, target, 1, 5
        ):
            candidate = points + points[-2::-1]
            back, parity = grid.travel(mode, candidate, 2, floor=floor)
            if back <= 60:
                return candidate, len(points) - 1, back, parity
            if returning and cost > 30:
                return None
            if not returning and first is None:
                first = (points, len(points) - 1, cost, phase)
            # Both directions share one movement allowance. There is no
            # better round trip after the shortest outward trip exceeds 30.
            if cost > 30:
                return first
        for point, _diag, _rough, swept in grid.neighbours(here, 2, floor):
            if not others.isdisjoint(swept):
                continue
            fee, end = grid.travel(mode, (here, point), 2, phase, floor=floor)
            if cost + fee >= best.get((point, end), 61):
                continue
            best[point, end] = cost + fee
            heapq.heappush(todo, (cost + fee, point, end, points + (point,)))
    return first


def audit(mode, goal, friends, others, walk):
    path, i, feet, parity = walk
    require(
        path
        and path[0] == START
        and 0 <= i < len(path)
        and 0 <= feet <= 60
        and not (friends & others),
        "invalid move",
    )
    for end in (path[0], path[i], path[-1]):
        require(
            set(grid.cells(end, 2)).isdisjoint(others | friends),
            "overlapping footprints",
        )
    require(
        goal in friends and path[i:] in ((path[i],), tuple(reversed(path[: i + 1]))),
        "bad contact",
    )
    consistent(original.nav.view(mode, path[i], 2, goal, 1, 5), "out of touch range")
    require(all(set(grid.cells(p, 2)) <= floor for p in path), "off map")
    count = diagonals = 0
    for a, b in itertools.pairwise(path):
        moves = [m for m in grid.neighbours(a, 2, floor) if m[0] == b]
        require(
            len(moves) == 1 and others.isdisjoint(moves[0][3]),
            "hostile or wall on swept path",
        )
        _, diag, rough, _ = moves[0]
        count += 5 * (1 + int(rough))
        diagonals += int(diag)
    add = 5 * (diagonals // 2) if mode == "alternating" else 0
    consistent(
        count + add == feet
        and parity == (diagonals % 2 if mode == "alternating" else 0)
        and grid.travel(mode, path, 2, floor=floor) == (feet, parity),
        "disagreeing travel totals",
    )


def occupied(g):
    friends = set()
    others = set()
    for p in g.present():
        (friends if isinstance(p.i, int) else others).update(p.tiles)
    return frozenset(friends), frozenset(others)


def offer(g, holder, returning):
    p = g.party[holder]
    allies, others = occupied(g)
    if not p.active or p.vanish is not None or p.pos not in allies:
        return None
    return route(g.mode, p.pos, allies, others, returning)


@contextmanager
def support(holder, returning, history):
    play, begin, enter, aim, dance = (
        AIR.play,
        AIR.round_turn,
        AIR.entry_effects,
        AIR.aim,
        AIR.dance,
    )

    def init(g):
        p = g.party[holder]
        require(
            p.awake
            and p.level("Paladin") == 13
            and not g.tick
            and g.floor == floor
            and all(original.SHAPE.isdisjoint(q.tiles) for q in g.present()),
            "pre-deployment",
        )
        g.steed = [None, [], None, 0, 0]
        g.steed_location = START
        g.steed_gone = False
        history.append(g.steed)
        return play(g)

    def problem(g, reason):
        if (
            not g.steed[0]
            and not g.steed_gone
            and not g.departed
            and not g.party[holder].life.dead
        ):
            g.steed[0] = [reason, g.tick, g.owner, bool(g.steed[2])]

    def walk(g, p, n, previous=None):
        if set(grid.cells(g.steed_location, 2)).intersection(p.tiles):
            problem(g, "occupied")
        return enter(g, p, n, previous)

    def watch(g, p):
        cast = dance(g, p)
        if cast and original.nav.view(g.mode, p.pos, p.size, g.steed_location, 2, 20):
            problem(g, "dance")
        return cast

    def target(g, p, enemies, radius, reach, shape="ball"):
        chosen = aim(g, p, enemies, radius, reach, shape)
        if chosen and chosen[0] in original.fort_aid.footprint(
            g.mode,
            tuple(sorted(grid.cells(g.steed_location, 2))),
            radius,
            shape,
            g.floor,
        ):
            problem(g, "area")
        return chosen

    def after(g, uid):
        if not g.departed and uid == holder and g.steed[2] and g.party[holder].awake:
            g.steed[3] += 1
        begin(g, uid)
        h = g.party[holder]
        if h.life.dead:
            g.steed_gone = True
        if (
            uid != holder
            or g.steed_gone
            or g.committed_trip
            or g.departed
            or g.steed[2]
            or g.steed[0]
            or h.hp
            or not g.live()
        ):
            return
        plan = offer(g, holder, returning)
        when = [
            g.tick,
            uid,
            g.queue.index(uid),
            list(h.pos),
            int(h.life.stable),
            int(bool(plan)),
        ]
        g.steed[1].append(when)
        if not plan:
            return
        allies, foes = occupied(g)
        audit(g.mode, h.pos, allies, foes, plan)
        fund = g.total("steed-touch/" + str(holder), 2, 8) + 2
        require(
            g.owner == uid and h.hp == 0 and not h.life.dead and not g.steed[2],
            "duplicate turn",
        )
        p0 = tuple(h.slots)
        h.life.heal(fund)
        require(h.hp == fund and tuple(h.slots) == p0, "unpaid or duplicated healing")
        g.steed_location = plan[0][-1]
        g.steed[2] = [when, plan, sorted(allies), sorted(foes), fund]
        g.steed[4] = int(h.awake)

    with (
        patch.object(AIR, "play", init),
        patch.object(AIR, "round_turn", after),
        patch.object(AIR, "entry_effects", walk),
        patch.object(AIR, "dance", watch),
        patch.object(AIR, "aim", target),
    ):
        yield
