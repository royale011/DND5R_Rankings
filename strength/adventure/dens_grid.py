"""Independent integer path, swept-volume, sight and sensor reconstruction."""

import json
import math
from fractions import Fraction
from functools import lru_cache
from itertools import pairwise, product

from . import cove_routes
from . import grid_audit as grid
from . import treasury_sight as sight
from .field_profiles import require
from .grid_policy import consistent
from .live_pilot import HERE
from .validation import digest

MAP = json.loads((HERE / "dens_board.json").read_bytes())


def expand(rows):
    return {
        (x, y)
        for y, *bounds in rows
        for a, b in zip(bounds[::2], bounds[1::2], strict=True)
        for x in range(a, b + 1)
    }


FREE = expand(MAP["rows"]) | {(27, i) for i in range(16, 22)}
WET = expand(MAP["acid"])
SPIRES = {(32, 17), (32, 19)}
NODES = [
    (5 * x, 5 * y, 0)
    for x, y in MAP["shelf"]
    + sight.lane.DATA["west"][-2::-1]
    + cove_routes.MAP["paths"]["shore"][-2::-1]
]
TRACK = [list(NODES[0])] + [
    q for p, r in pairwise(NODES) for q in grid.trail(list(p), list(r))[1:]
]
GATE = 2
WATCH = TRACK.index([230, 70, 0])
END = TRACK.index([250, 115, 0])
VAULT = TRACK.index([275, 230, 0])
WEST = TRACK.index([240, 245, 0])
COVE = len(TRACK) - 1
ZONES = (
    ["B13-turn", "stop/B13-entry>B13-turn/1", "B13-entry"]
    + [f"dens/{i}" for i in range(3, COVE)]
    + ["cove"]
)


def wall(p):
    x, y, z = p
    return (
        (x // 5, y // 5) not in FREE
        or (x == 135 and z < 5)
        or z < 0
        or z > (80 if x <= 175 and y >= 80 else 35)
        or ((x // 5, y // 5) in SPIRES and z < 10)
    )


def water(p):
    return p[2] == 0 and (p[0] // 5, p[1] // 5) in WET


def delta(p, q):
    return grid.diff(p, q)


def span(m, p, q):
    return grid.span(delta(p, q), m)


def sweep(p, q):
    return [t for t in product(*map(set, zip(p, q, strict=True))) if tuple(p) != t]


def price(m, p, q, odd):
    v = delta(p, q)
    consistent(
        max(map(abs, v)) == 5 and all(x in (-5, 0, 5) for x in v), "not adjacent"
    )
    d = m == "alternating" and sum(x != 0 for x in v) > 1
    return 5 + 5 * int(d and odd), int(bool(d) ^ bool(odd))


def squares(p, size):
    offsets = range(-1, 2) if size == 3 else range(size)
    return [(p[0] + x * 5, p[1] + y * 5, p[2]) for x, y in product(offsets, repeat=2)]


def travel(m, steps, size=1, terrain=True):
    spent = odd = 0
    for a, b in pairwise(steps):
        cost, odd = price(m, a, b, odd)
        spent += cost
        if terrain:
            consistent(
                all(not wall(p) for v in sweep(a, b) for p in squares(v, size)),
                "corner or ceiling",
            )
    return spent, odd


@lru_cache(maxsize=10000)
def segment(a, b):
    # Traverse the open intervals between all vertical and horizontal
    # grid intersections with exact rational arithmetic.
    for x, y in product((-25, 25), repeat=2):
        for i, j in [(0, 0), *product((-24, 24), repeat=2)]:
            pairs = [(a[0] * 10 + x, b[0] * 10 + i), (a[1] * 10 + y, b[1] * 10 + j)]
            cuts = [0, 1]
            for u, v in pairs:
                for t in range(min(u, v) // 50 * 50 - 25, max(u, v), 50):
                    if min(u, v) < t < max(u, v):
                        cuts.append(Fraction(t - u, v - u))
            ok = True
            for l, r in pairwise(sorted(cuts)):
                mid = (l + r) / 2
                cols = [(u + (v - u) * mid) / 50 for u, v in pairs]
                p = tuple(math.floor(val + 0.5) for val in cols)
                if p not in FREE or p in SPIRES and a[2] + (b[2] - a[2]) * mid < 10:
                    ok = False
                    break
                if l == r and not all(
                    q in FREE
                    for q in product(*[(math.floor(v), math.ceil(v)) for v in cols])
                ):
                    ok = False
                    break
            if ok:
                return True
    return False


def visible(m, origin, size, p, d):
    return any(
        span(m, q, p) <= d and segment(tuple(q), tuple(p))
        for q in squares(origin, size)
    )


def chart(m):
    require(
        MAP["sha256"]
        == "57fb09217fe3fe4c9d6ebbf20e7d9d94d532e9567f19f91b84c2c2340988b57f"
        and (GATE, WATCH, END, VAULT, WEST, COVE) == (2, 21, 30, 56, 66, 132)
        and ZONES[GATE] == "B13-entry",
        "unexpected area",
    )
    consistent(
        TRACK[VAULT:]
        == list(reversed(sight.lane.PATH[: sight.lane.SITES.index((55, 46)) + 1])),
        "old map via B3",
    )
    consistent(all(not wall(v) for v in TRACK[: WEST + 1]), "stopped inside rock")
    travel(m, TRACK[: WEST + 1])
    rows = []
    for i, p in enumerate(TRACK):
        witnesses = [
            visible(m, [x * 5, y * 5, 0], 2, p, 60) if i <= WEST else False
            for x, y in MAP["sentries"]
        ]
        rows.append(
            {
                "grid": m,
                "i": i,
                "x": p[0] // 5,
                "y": p[1] // 5,
                "zone": ZONES[i],
                "acid": int(water(p)),
                "westSees": int(witnesses[0]),
                "eastSees": int(witnesses[1]),
                "window": int(WATCH <= i <= END),
            }
        )
    return rows


@lru_cache(maxsize=2)
def course(m):
    steps, status = sight.itinerary(m, True, False, False)
    require(status == "visualized", "lost previous view")
    new = []
    for item in steps:
        row = {**item}
        cells = row["cells"]
        if cells[0] == [175, 80, 5] and cells[-1] == [160, 90, 5]:
            require(
                (160, 85, 5) in sweep(*cells[-2:]) and wall((160, 85, 5)),
                "earlier conflict changed",
            )
            cells = row["cells"] = [cells[0], [170, 85, 5], [165, 90, 5], cells[-1]]
        if cells[0][2] == 5 and cells[-1][2] == 5:
            feet, _ = travel(m, cells)
            consistent(feet == row["feet"] <= 30, "eye movement")
        observers = []
        for k, pos in sorted(cove_routes.MAP["watchers"].items()):
            samples = [p for p in cells if 205 <= p[0] <= 285 and p[1] <= 170]
            distances = [
                span(m, v, t)
                for t in samples
                for v in squares((*[z * 5 for z in pos], 0), 2)
                if segment(tuple(v), tuple(t))
            ]
            if distances and min(distances) <= 60:
                observers.append(
                    {
                        "name": k,
                        "feet": min(distances),
                        "sight": True,
                        "response": "hold-ambush",
                    }
                )
        row["observers"] = observers
        new.append(row)
    require(
        sum(v["cells"] != q["cells"] for v, q in zip(steps, new, strict=True)) == 1,
        "wrong displaced leg",
    )
    return new


def check_eye(m, eye):
    total = [0, 0, 0]
    steps = course(m)
    last = -1
    for entry, expected in zip(eye["log"], steps, strict=True):
        consistent(
            entry == {**expected, "at": entry["at"], "id": entry["id"]}
            and entry["at"] >= last + 6,
            "unpaid or stale eye step",
        )
        last = entry["at"]
        if not expected["approach"]:
            total = [a + b for a, b in zip(total, entry["vector"], strict=True)]
    require(
        total == [-215, -380, 0]
        and eye["course"]["marked"]
        and not eye["course"]["missing"]
        and last < eye["sensor"]["until"]
        and eye["picture"]["at"] == last,
        "unknown endpoint",
    )
    return digest(steps)
