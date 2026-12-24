"""Printed floor connections in map 1.2. Every edge is 5 feet, including vertical edges."""

from dataclasses import dataclass

from . import grid_policy as policy
from .chain_catalog import require

# V13, V12 and the V14/V15 junction share the same map origin as museum_path.
# Use an explicit height axis, not flat distances between floors.
GRAND = (-6, 1, 0)
DISPLAY = (6, 4, 0)
INSIDE = (5, 4, 0)
VENT = (0, 6, 2)
TOP = (6, 0, 6)
PANE = (4, 1, 12)
GARDEN = (10, 1, -6)


def span(a, b, alt=False):
    # A separate range query starts a fresh diagonal count.
    z, y, x = sorted(abs(i - j) for i, j in zip(a, b, strict=True))
    return 5 * (x + (y // 2 if alt else 0))


def next_cost(a, b, odd, alt):
    step = tuple(abs(i - j) for i, j in zip(a, b, strict=True))
    policy.consistent(max(step) == 1, "broken edge")
    diag = sum(step) > 1
    return 10 if diag and alt and odd else 5, bool(odd) != diag


def segment(a, b):
    # Orthogonal when walking a narrow turn; do not cut through walls.
    require(sum(i != j for i, j in zip(a, b, strict=True)) == 1, "not an axis")
    delta = tuple((j > i) - (j < i) for i, j in zip(a, b, strict=True))
    while a != b:
        a = tuple(i + j for i, j in zip(a, delta, strict=True))
        yield a


@dataclass(frozen=True)
class Edge:
    to: tuple
    part: str
    factor: int = 1

    def debit(self, a, odd, alt):
        cost, parity = next_cost(a, self.to, odd, alt)
        return cost * self.factor, parity


def roof(bird, slow=False, rise="slope"):
    # There is no move from V13 to an outside square. The east-wall alarm
    # protects a DOOR. The separate aperture connects to V12 only.
    x = INSIDE
    edges = []

    def line(point, tag, factor=1):
        nonlocal x
        for dst in segment(x, point):
            edges.append(Edge(dst, tag, factor))
        x = point

    require(rise in ("slope", "vertical", "two-axes"), "flight geometry")
    if bird and rise == "vertical":
        line((5, 4, 2), "lift")
    levels = {"slope": (0, 1, 2, 2), "two-axes": (1, 1, 1, 2), "vertical": (2, 2, 2, 2)}
    for (a, b), height in zip(
        ((4, 4), (3, 5), (2, 6), (1, 6)), levels[rise], strict=True
    ):
        x = (a, b, height if bird else 0)
        edges.append(Edge(x, "approach"))
    if not bird:
        line((1, 6, 2), "scale", 2)
    line(VENT, "duct", 2 if bird and slow else 1 if bird else 3)
    line((-1, 6, 2), "emerge")
    if not bird:
        line((-1, 6, 0), "lower", 2)
    h = x[2]
    line((-1, -1, h), "east aisle")
    line((6, -1, h), "V14")
    line((6, 0, h), "V15")
    line((6, 0, h + 6), "stairs", 1 if bird else 2)
    line((4, 0, h + 6), "attic")
    line((4, 1, h + 6), "attic")
    line(PANE, "skylight", 1 if bird else 2)
    # The exterior extension is a project layout: clear roof and landing.
    line((4, 1, 13), "outside")
    line((10, 1, 13), "edge")
    line(GARDEN, "descent" if bird else "drop")
    return tuple(edges)


def verify(edges, alt, bird=False):
    prev = INSIDE
    cells = [e.to for e in edges]
    require(
        cells.count(VENT) == 1 and cells.count(PANE) == 1 and cells[-1] == GARDEN,
        "wrong endpoints",
    )
    odd = False
    for e in edges:
        target = e.to
        amount, nxt = e.debit(prev, odd, alt)
        parts = [abs(i - j) for i, j in zip(prev, target, strict=True)]
        diag = sum(parts) > 1
        policy.consistent(
            max(parts) == 1
            and amount == 5 * e.factor * (1 + int(odd and alt and diag))
            and nxt == (odd != diag),
            "discontinuous movement",
        )
        if prev[0] == 0 or target[0] == 0:
            policy.consistent(
                target[1] in (-1, 6) and (prev[1] == -1 or VENT in (prev, target)),
                "wall crossing",
            )
        if target[0] < 0:
            policy.consistent(span(target, GRAND, alt) > 5, "statue in reach")
        prev = target
        odd = nxt
    require(
        [e.factor for e in edges if e.part == "stairs"] == [1 if bird else 2] * 6,
        "stair cost",
    )


def paths():
    for name in ("walk", "fly", "narrow", "vertical", "vertical-narrow", "two-axes"):
        bird = name != "walk"
        course = roof(
            bird,
            "narrow" in name,
            "vertical"
            if name.startswith("vertical")
            else "two-axes"
            if name == "two-axes"
            else "slope",
        )
        for mode in policy.MODES:
            alt = mode == "alternating"
            verify(course, alt, bird)
            pos = INSIDE
            total = 0
            odd = False
            for i, e in enumerate(course):
                cost, odd = e.debit(pos, odd, alt)
                if e.part == "drop":
                    cost = 0
                total += cost
                yield dict(
                    method=name,
                    mode=mode,
                    n=i + 1,
                    leg=e.part,
                    x=e.to[0],
                    y=e.to[1],
                    height=e.to[2] * 5,
                    cost=cost,
                    cumulative=total,
                )
                pos = e.to


def course_for(mode):
    return (
        "narrow" in mode,
        "vertical"
        if mode.startswith("vertical")
        else "two-axes"
        if mode == "two-axes"
        else "slope",
    )


def alternatives():
    # Enumerate all legal continuous ascents over the same surveyed
    # four horizontal steps. No extra distance for a second axis if the
    # table allows a diagonal with a change of height.
    from itertools import combinations

    for mode in policy.MODES:
        alt = mode == "alternating"
        for i, j in combinations(range(4), 2):
            z = 0
            prev = INSIDE
            total = 0
            odd = False
            triple = False
            for k, (x, y) in enumerate(((4, 4), (3, 5), (2, 6), (1, 6))):
                z += int(k in (i, j))
                triple |= y != prev[1] and z != prev[2]
                c, odd = next_cost(prev, (x, y, z), odd, alt)
                total += c
                prev = (x, y, z)
            yield dict(mode=mode, a=i + 1, b=j + 1, threeAxes=int(triple), feet=total)
