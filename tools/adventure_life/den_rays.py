"""Exact segment intervals for the authored H6 screen and four-corner test."""

from fractions import Fraction
from functools import cache
from itertools import product

from strength.adventure.grid_policy import consistent

from den_inputs import floor


def make():
    chapter = floor()
    return {(x, y): z for x, y, z in chapter["floor"] + chapter["entry"]}


@cache
def area(zone="H6"):
    if zone == "H6":
        return make()
    if zone == "H8":
        from den_lair import lair

        m = lair()
        return {(x, y): z for x, y, z in m["floor"] + m["entry"]}
    consistent(zone == "H7", "unmapped room")
    from den_bridge import bridge

    return {(x, y): z for x, y, z in bridge()["floor"]}


corners = tuple(product((-49, 49), repeat=2))
sample = corners + ((0, 0), (0, -49), (0, 49), (-49, 0), (49, 0))


def blocked(a, b, left, right):
    lo, hi = 0, 1
    for p, q, l, h in zip(a, b, left, right, strict=True):
        if p == q:
            if p < l or p > h:
                return False
        else:
            i, j = sorted((Fraction(l - p, q - p), Fraction(h - p, q - p)))
            lo = max(i, lo)
            hi = min(j, hi)
            if lo > hi:
                return False
    return True


def through(p, q, u, v, zone="H6"):
    a = (p[0] * 100 + u[0], p[1] * 100 + u[1], p[2] * 100 + 90)
    b = (q[0] * 100 + v[0], q[1] * 100 + v[1], q[2] * 100 + 90)
    blockers = set()
    for x in range(min(p[0], q[0]), max(p[0], q[0]) + 1):
        for y in range(min(p[1], q[1]), max(p[1], q[1]) + 1):
            z = area(zone).get((x, y))
            i, j = x * 100, y * 100
            if blocked(
                a,
                b,
                (i - 50, j - 50, -1),
                (i + 50, j + 50, 100 * z if z is not None else 500),
            ):
                return None
            if (
                z is not None
                and (x, y, z) not in (p, q)
                and blocked(
                    a, b, (i - 48, j - 48, z * 100), (i + 48, j + 48, z * 100 + 100)
                )
            ):
                blockers.add((x, y, z))
    return frozenset(blockers)


@cache
def paths(p, q, zone="H6"):
    consistent(
        area(zone).get(p[:2]) == p[2] and area(zone).get(q[:2]) == q[2], "out of map"
    )
    table = []
    for a in corners:
        candidates = tuple(through(p, q, a, b, zone) for b in corners)
        if any(k is not None for k in candidates) or any(
            through(p, q, a, b, zone) is not None for b in sample[4:]
        ):
            table.append(candidates)
    return tuple(table)


def cover(p, q, figures, zone="H6"):
    table = paths(tuple(p), tuple(q), zone)
    consistent(table, "total cover")
    return min(
        sum(r is None or not r.isdisjoint(figures) for r in chunk) for chunk in table
    )
