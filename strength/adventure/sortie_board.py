"""One registered footprint for the open S2/S3 doorway, movement, cover and targets."""

from functools import lru_cache
from itertools import product

from . import patrol_sight as door
from .chain_catalog import read, require
from .fort_map import cells, gap, neighbours, ray, travel
from .grid_policy import consistent
from .lifeline_grid import feet

# Keep the original (2,8) outer landing. Add only the breach, never an open ring around S3.
MOUTH = frozenset(((2, 8), (3, 8), (2, 9), (3, 9)))
DOOR = (3, 9)
START = ((4, 10), (5, 10), (5, 11), (6, 9), (6, 11))
WIDE = ((5, 13), (5, 8), (3, 11), (7, 9), (7, 11))


@lru_cache(None)
def interior():
    poly = next(r["points"] for r in read(*door.SOURCE)["mapRegions"] if r["area"] == "190")

    def inside(cell):
        x, y = door.point(cell)
        return (
            sum(
                (b > y) != (v > y) and x < (c - a) * (y - b) / (v - b) + a
                for (a, b), (c, v) in zip(poly, poly[1:] + poly[:1], strict=True)
            )
            % 2
        )

    return frozenset(p for p in product(range(1, 10), range(6, 15)) if inside(p))


@lru_cache(24)
def layout(base, opened):
    return base | interior() | (MOUTH if opened else frozenset())


def poses(mask, placement):
    require(0 <= mask < 32 and placement in ("opening", "south"), "unregistered defence")
    return tuple(
        (door.SEATS[placement][mask & 1] if not i else WIDE[i] if mask >> i & 1 else START[i])
        for i in range(5)
    )


@lru_cache(120000)
def path(a, b, floor):
    if b < a:
        return path(b, a, floor)
    one, two = a in interior(), b in interior()
    if one != two:
        if DOOR not in floor:
            return None
        if (
            a not in MOUTH
            and b not in MOUTH
            and not all(door.crosses(door.point(a), door.point(b), u, v) for u, v in door.OPENINGS)
        ):
            return None
    return ray(a, b, floor)


@lru_cache(120000)
def sight(mode, a, n, b, m, reach, floor):
    return any(
        gap(mode, s, t) <= reach and path(s, t, floor) is not None for s in cells(a, n) for t in cells(b, m)
    )


@lru_cache(24000)
def zone(mode, points, radius, shape, floor):
    return frozenset(
        t
        for t in floor
        if any(
            (
                gap(mode, x, t) <= radius
                if shape == "ball"
                else -2 <= x[0] - t[0] <= 3 and -2 <= x[1] - t[1] <= 3
            )
            and path(x, t, floor) is not None
            for x in points
        )
    )


def cover(g, a, b):
    if g.dist(a, b) <= 5:
        return 0
    barrier = {c for u in g.present() if u is not a and u is not b for c in u.tiles}
    return (
        0
        if any(
            v is not None and barrier.isdisjoint(v)
            for x in a.tiles
            for y in b.tiles
            for v in (path(x, y, g.floor),)
        )
        else 2
    )


def audit(mode, base):
    inner = interior()
    require(not base & inner and DOOR not in base, "check doorway fit")
    opened = layout(base, True)
    closed = layout(base, False)
    for place in ("opening", "south"):
        for mask in range(32):
            row = poses(mask, place)
            consistent(len(set(row)) == 5 and set(row) <= inner, "invalid office formation")
        for a, b in zip(poses(0, place), poses(31, place), strict=True):
            consistent(gap(mode, a, b) == feet(mode, a, b) <= 15, "retreat allowance")
    for n in [1, 2]:
        for a in sorted(opened):
            if not set(cells(a, n)) <= opened:
                continue
            for b, diag, rough, _ in neighbours(a, n, opened):
                for phase in (0, 1):
                    cost, end = travel(mode, (a, b), n, phase, floor=opened)
                    inc = mode == "alternating" and diag
                    consistent((cost, end) == (5 * (1 + rough + phase * inc), phase ^ inc), "edge cost")
    for a in base:
        for b in inner:
            consistent(path(a, b, closed) is None, "through closed door")
            consistent(
                gap(mode, a, b) == feet(mode, a, b) and path(a, b, opened) == path(b, a, opened),
                "range mismatch",
            )
    return {"inside": len(inner), "outside": len(base), "breach": len(opened - closed)}
