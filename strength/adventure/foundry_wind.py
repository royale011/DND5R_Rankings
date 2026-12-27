"""A 60 ft by 10 ft line. Choose a corner of the emitter's square, then a visible direction."""

from functools import cache
from math import hypot

from strength.adventure import grid_policy as grid
from strength.adventure.chain_catalog import require


def portion(origin, axis, cell):
    # Clip a unit square to the rectangular beam. All measures in 5 ft squares.
    x, y = cell
    ox, oy = origin
    dx, dy = axis
    polygon = [
        (x + i * 0.5 - ox, y + j * 0.5 - oy)
        for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))
    ]
    for a, b, k in ((-dx, -dy, 0), (dx, dy, 12), (-dy, dx, 1), (dy, -dx, 1)):
        result = []
        for i, q in enumerate(polygon):
            p = polygon[i - 1]
            u = a * p[0] + b * p[1] - k
            v = a * q[0] + b * q[1] - k
            if (u > 0) != (v > 0):
                t = u / (u - v)
                result.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
            if v <= 0:
                result.append(q)
        polygon = result
    return (
        abs(
            sum(
                x * polygon[i - 1][1] - y * polygon[i - 1][0]
                for i, (x, y) in enumerate(polygon)
            )
        )
        * 0.5
    )


@cache
def vectors(position, formation):
    output = []
    for i, j in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        origin = (position[0] + i / 2, position[1] + j / 2)
        options = {(i, 0), (0, j), (i, j)}
        for _, spot in formation:
            x, y = (2 * (a - b) for a, b in zip(spot, origin, strict=True))
            if i * x > 0 or j * y > 0:
                options.add((x, y))
        for x, y in sorted(options):
            norm = hypot(x, y)
            axis = x / norm, y / norm
            areas = tuple(portion(origin, axis, t) for name, t in formation)
            hit = tuple(
                name
                for (name, _), area in zip(formation, areas, strict=True)
                if area >= 0.5 - 1e-10
            )
            output.append((origin, axis, areas, hit))
    return tuple(output)


@cache
def targets(position, formation):
    groups = {v[-1] for v in vectors(position, formation) if v[-1]}
    require(groups, "no target")
    return tuple(sorted(groups))


@cache
def audit(position, formation):
    # Independent integration along x. The vertical limits follow from the
    # forward and lateral projection of each point relative to the vertex.
    n = 384
    for origin, axis, areas, hit in vectors(position, formation):
        dx, dy = axis
        ox, oy = origin
        for (name, (x, y)), original in zip(formation, areas, strict=True):
            area = 0.0
            for j in range(n):
                s = x - 0.5 + (j + 0.5) / n - ox
                low, high = y - 0.5 - oy, y + 0.5 - oy
                for a, b, lo, hi in ((dx, dy, 0, 12), (-dy, dx, -1, 1)):
                    if not b:
                        if not lo <= a * s <= hi:
                            high = low
                    else:
                        u, v = sorted(((lo - a * s) / b, (hi - a * s) / b))
                        low = max(low, u)
                        high = min(high, v)
                area += max(0.0, high - low) / n
            grid.consistent(
                abs(area - original) < 2 / n
                and (abs(area - 0.5) < 2 / n or (name in hit) == (area >= 0.5)),
                "different line footprint",
            )
    return len(vectors(position, formation)) * len(formation)
