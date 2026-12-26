"""Local five-foot cells based on map 4.2; x east, y north from the west gate panel."""

import heapq
import json
import subprocess
from functools import lru_cache
from itertools import pairwise, product
from pathlib import Path

from .chain_catalog import require
from .grid_policy import choose, consistent

PARTY = ((-2, -6), (-1, -5), (-2, -5), (-1, -6))
VETERANS = ((-3, -3), (0, -3), (2, -3))
DEMONS = ((-1, -2), (-4, -2), (1, -2))
SIEGE = (0, 5)
GATE = frozenset(((0, 0), (1, 0)))
S4_DOOR = (-4, 3)
STONE = (3, 9)
ROCKS = frozenset(((0, -4), (-3, -5)))
DEBRIS = frozenset(
    {(x, y) for x in range(-6, -2) for y in range(7, 11)}
    | {(x, y) for x in (3, 4, 5) for y in (2, 3, 4, 5)}
    | {(-5, 6), (-2, 8)}
)
COURT = frozenset(product(range(-9, 7), range(-7, 0)))
HALL = frozenset(
    (x, y)
    for x, y in product(range(-7, 7), range(1, 12))
    if not (x < -4 and y < 5) and (2 * x - 11) ** 2 + (2 * y - 21) ** 2 >= 74
)
# Southwest tower is a separate vertical connection; no shortcut through its walls.
APPROACH = frozenset(product(range(-7, 5), range(-29, -7)))
FLOOR = COURT | HALL | GATE | APPROACH
DIRS = tuple(v for v in product((-1, 0, 1), repeat=2) if v != (0, 0))


@lru_cache(None)
def cells(p, n=1):
    x, y = p
    return tuple((x + i, y + j) for i in range(n) for j in range(n))


@lru_cache(None)
def gap(mode, a, b):
    x, y = abs(a[0] - b[0]), abs(a[1] - b[1])
    return 5 * (max(x, y) + (min(x, y) // 2 if mode == "alternating" else 0))


@lru_cache(100000)
def between(mode, a, n, b, m):
    x = max(0, a[0] - b[0] - m + 1, b[0] - a[0] - n + 1)
    y = max(0, a[1] - b[1] - m + 1, b[1] - a[1] - n + 1)
    return gap(mode, (0, 0), (x, y))


@lru_cache(90000)
def ray(a, b, floor=FLOOR):
    if a > b:
        return ray(b, a, floor)
    x, y = a
    dx, dy = b[0] - x, b[1] - y
    if y <= 0 <= b[1] or b[1] <= 0 <= y:
        if not dy:
            return () if a in GATE and b in GATE else None
        if dy < 0:
            return descending(a, b, floor)
        for t in (max(-1, 4 * y), min(1, 4 * b[1])):
            k = 4 * dy * x + (t - 4 * y) * dx
            if k < -2 * dy or k > 6 * dy:
                return None
    return internal(a, b, floor)


def descending(a, b, floor):
    x, y = b
    dx, dy = a[0] - x, a[1] - y
    for t in (max(-1, 4 * y), min(1, 4 * a[1])):
        k = 4 * dy * x + (t - 4 * y) * dx
        if k < -2 * dy or k > 6 * dy:
            return None
    return internal(a, b, floor)


def internal(a, b, floor):
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = max(abs(dx), abs(dy))
    pts = tuple(
        (a[0] + (2 * dx * j + length) // (2 * length), a[1] + (2 * dy * j + length) // (2 * length))
        for j in range(1, length)
    )
    return pts if all(t in floor for t in pts) else None


@lru_cache(80000)
def lanes(a, n, b, m, floor=FLOOR):
    return tuple(route for u in cells(a, n) for v in cells(b, m) if (route := ray(u, v, floor)) is not None)


@lru_cache(None)
def neighbours(p, n, floor=FLOOR):
    x, y = p
    out = []
    for dx, dy in DIRS:
        dest = (x + dx, y + dy)
        swept = set(cells(dest, n))
        if dx and dy:
            swept.update(cells((x + dx, y), n))
            swept.update(cells((x, y + dy), n))
        if not swept <= floor:
            continue
        out.append(
            (
                dest,
                bool(dx and dy),
                not (DEBRIS | ROCKS).isdisjoint(set(cells(dest, n)) - set(cells(p, n))),
                tuple(swept - set(cells(p, n))),
            )
        )
    return tuple(out)


def travel(mode, path, n=1, carry=0, *, floor=FLOOR):
    spent = 0
    for a, b in pairwise(path):
        options = [k for k in neighbours(a, n, floor) if k[0] == b]
        require(len(options) == 1, "wall, jump or occupied corner")
        _, diagonal, rough, _ = options[0]
        spent += 5 * (1 + int(rough) + int(mode == "alternating" and diagonal and carry))
        if diagonal and mode == "alternating":
            carry ^= 1
    return spent, carry


@lru_cache(100000)
def shortest(mode, origin, n, goal, m, reach, blocked=(), stop=(), carry=0, limit=240, *, floor=FLOOR):
    """A paid route to reach. Allies can be crossed, but not occupied at the end."""
    if between(mode, origin, n, goal, m) <= reach:
        return (origin,), 0, carry
    ban = set(blocked) | set(cells(goal, m))
    occupied = set(stop) | ban

    def cost(p):
        return max(0, between(mode, p, n, goal, m) - reach)

    heap = [(cost(origin), 0, 0, origin, carry, (origin,))]
    best = {(origin, carry): 0}
    while heap:
        _, spent, steps, p, parity, route = heapq.heappop(heap)
        if spent != best.get((p, parity)):
            continue
        if cost(p) == 0 and not occupied.intersection(cells(p, n)):
            return route, spent, parity
        for q, diag, rough, swept in neighbours(p, n, floor):
            if not ban.isdisjoint(swept):
                continue
            extra = diag and mode == "alternating"
            price = spent + 5 * (1 + int(rough) + int(extra and parity))
            remaining = cost(q)
            phase = parity ^ int(extra)
            if price + remaining > limit or price >= best.get((q, phase), limit + 1):
                continue
            best[q, phase] = price
            heapq.heappush(heap, (price + remaining, price, steps + 1, q, phase, (*route, q)))
    return None


def inputs():
    points = sorted(COURT | GATE | APPROACH)
    return {
        "floor": sorted(FLOOR),
        "debris": sorted(DEBRIS),
        "origins": points,
        "targets": cells(SIEGE, 2),
        "spawns": PARTY,
        "foes": DEMONS,
    }


def check(mode, index, row):
    a, distances, rays = row
    a = tuple(a)
    require(a in FLOOR, "invalid measurement")
    consistent(distances == [gap(mode, a, p) for p in cells(SIEGE, 2)], "inconsistent range")
    consistent(rays == [ray(a, p) is not None for p in cells(SIEGE, 2)], "inconsistent line")
    for m in (1, 2):
        for target in DEMONS:
            consistent(
                between(mode, a, m, target, 2)
                == min(gap(mode, p, t) for p in cells(a, m) for t in cells(target, 2)),
                "footprint",
            )


def verify():
    receipt = json.loads(
        subprocess.check_output(
            ["node", str(Path(__file__).with_suffix(".mjs"))], input=json.dumps(inputs()).encode(), timeout=45
        )
    )
    rows = {k: dict(enumerate(items)) for k, items in receipt.items()}
    require(all(len(g) == len(COURT | GATE | APPROACH) for g in rows.values()), "missing positions")
    return receipt, choose(rows, check)
