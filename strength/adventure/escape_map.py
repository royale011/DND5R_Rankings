"""Local route bounds from map 23. No occupied-square or guarded path is certified."""

import heapq
from functools import cache
from itertools import pairwise, product

from . import grid_policy as grid
from .decision_trials import table
from .field_profiles import require

# Five-foot cells. Origin = the SE corner of 11b. X east, Y south.
# Insets of the plan are approximations. Read the legend and door glyphs;
# the clickable rectangles on the scan are not walls. Leave the northern
# cap out of the route, and do not cut corners or traverse the slab.
STARTS = ((1, -3), (2, -3))
GOALS = {"11a": (-4, 2), "hall": (-4, 12), "rally": (2, 21)}
DOORS = (-5, -4)
TURNS = ("ordinary", "dash", "sprint")


def rect(x, y, w, h):
    return set(product(range(x, x + w), range(y, y + h)))


FLOOR = frozenset(
    rect(1, -7, 2, 5)
    | rect(0, -6, 4, 4)
    | rect(-8, -8, 8, 8)
    | rect(-5, 0, 2, 2)
    | rect(-8, 2, 8, 6)
    | rect(-6, 8, 4, 4)
    | rect(-6, 12, 4, 10)
    | rect(-2, 20, 10, 2)
)
DIRECTIONS = tuple(d for d in product((-1, 0, 1), repeat=2) if d != (0, 0))


@cache
def neighbors(pos, row):
    x, y = pos
    forbidden = lambda a, b: (
        a not in FLOOR
        or b not in FLOOR
        or (
            {a[0], b[0]} == {-1, 0}
            and min(a[1], b[1]) < 0
            and not (a[1] == b[1] == row)
        )
    )
    valid = []
    for dx, dy in DIRECTIONS:
        q = x + dx, y + dy
        if forbidden(pos, q):
            continue
        diagonal = bool(dx and dy)
        if diagonal and any(
            forbidden(pos, t) or forbidden(t, q) for t in ((x + dx, y), (x, y + dy))
        ):
            continue
        # Opening a door is a separate operation. The route is monotone
        # in doors already opened, so revisiting one cannot cost it again.
        gate = (
            1
            if {x, q[0]} == {-1, 0} and y < 0
            else 2
            if {y, q[1]} == {0, 1}
            else 4
            if {y, q[1]} == {10, 11}
            else 0
        )
        if diagonal and gate:
            continue
        valid.append((q, diagonal, gate))
    return tuple(valid)


def search(mode, start, row, target):
    require(
        mode in grid.MODES and start in STARTS and row in DOORS and target in GOALS,
        "undeclared grid",
    )
    # Shortest distance first, without turn boundaries or any free opening.
    heap = [(0, start, 0, 0, [start])]
    best = {}
    while heap:
        cost, pos, odd, doors, trail = heapq.heappop(heap)
        if best.get((pos, odd, doors), 10**5) <= cost:
            continue
        best[pos, odd, doors] = cost
        if pos == GOALS[target]:
            return trail, cost, doors
        for q, d, gate in neighbors(pos, row):
            alt = mode == "alternating" and d
            heapq.heappush(
                heap,
                (
                    cost + 5 * (1 + int(alt and odd)),
                    q,
                    odd ^ int(alt),
                    doors | gate,
                    [*trail, q],
                ),
            )
    raise ValueError("no unoccupied path")


def duration(trail, mode, row, closed, choice):
    # Follow this concrete shortest route. Reset diagonal cost at each
    # turn. Charge one free interaction per turn. No backdating a second
    # interaction after choosing Disengage or a Dash with the main action.
    require(choice in TURNS and mode in grid.MODES, "bad clock")
    opened = 0 if closed else 7
    trace = []
    index = 0
    for turn in range(1, 11):
        bonus = choice != "ordinary"
        main = choice == "sprint" or turn > 1
        budget = 30 * (1 + int(bonus) + int(main))
        used = 0
        odd = False
        handled = 0
        while index < len(trail) - 1:
            a, b = trail[index : index + 2]
            move = next((s for s in neighbors(a, row) if s[0] == b), None)
            grid.consistent(move is not None, "crossed a wall")
            _, diag, gate = move
            cost = 5 + 5 * int(odd and diag and mode == "alternating")
            if used + cost > budget:
                break
            if gate and not gate & opened:
                if handled:
                    break
                opened |= gate
                handled = gate
            used += cost
            if diag:
                odd = not odd
            index += 1
        trace.append([turn, used, budget, handled, index])
        if index == len(trail) - 1:
            return trace
    raise ValueError("unbounded exit")


def review(mode, key, entry):
    _row, start, target, closed, pace = key
    trail, length, doors, trace = entry
    grid.consistent(
        trail[0] == start
        and trail[-1] == GOALS[target]
        and len(set(trail)) == len(trail),
        "invalid route",
    )
    grid.consistent(doors == (3 if target == "11a" else 7), "missing door")
    diagonal = 0
    for (x, y), (u, v) in pairwise(trail):
        grid.consistent(max(abs(x - u), abs(y - v)) == 1 and (u, v) in FLOOR, "jump")
        diagonal += int(x != u and y != v)
    grid.consistent(
        length
        == 5 * (len(trail) - 1 + (diagonal // 2 if mode == "alternating" else 0)),
        "different path cost",
    )
    cursor = 0
    handled = 0
    for n, used, budget, d, last in trace:
        sub = trail[cursor : last + 1]
        cuts = sum(int(a != c and b != e) for (a, b), (c, e) in pairwise(sub))
        grid.consistent(
            used
            == 5 * (last - cursor + (cuts // 2 if mode == "alternating" else 0))
            <= budget
            and budget
            == 30 + 30 * int(pace != "ordinary") + 30 * int(n > 1 or pace == "sprint"),
            "incorrect Dash budget",
        )
        grid.consistent(d in (0, 1, 2, 4) and not (handled & d), "interaction reused")
        handled |= d
        cursor = last
    grid.consistent(
        cursor == len(trail) - 1 and handled == (doors if closed else 0),
        "missing door interaction",
    )


def comparison():
    cases = {m: {} for m in grid.MODES}
    rows = [
        [
            "grid",
            "gateY",
            "seatX",
            "seatY",
            "goal",
            "closed",
            "plan",
            "length",
            "rounds",
            "actualFeet",
            "trace",
            "guardedVerified",
        ]
    ]
    for mode, row, start, target in product(grid.MODES, DOORS, STARTS, GOALS):
        trail, cost, doors = search(mode, start, row, target)
        for closed, plan in product((False, True), TURNS):
            trace = duration(trail, mode, row, closed, plan)
            cases[mode][row, start, target, closed, plan] = trail, cost, doors, trace
            rows.append(
                [
                    mode,
                    row,
                    *start,
                    target,
                    int(closed),
                    plan,
                    cost,
                    len(trace),
                    sum(a[1] for a in trace),
                    "|".join("/".join(map(str, t)) for t in trace),
                    0,
                ]
            )
    return grid.choose(cases, review), table(rows)
