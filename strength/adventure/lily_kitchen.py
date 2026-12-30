"""Check the 7.2 template independently from the two grid rulers and from battle replay."""

import json
import math
import subprocess
from functools import cache
from pathlib import Path

from strength.adventure import friendly_grid
from strength.adventure import grid_policy as grid
from strength.adventure.chain_catalog import read, require
from strength.adventure.validation import digest

HERE = Path(__file__).parent


def sources():
    q = [
        ("book/book-xdmg.json", friendly_grid.RULE),
        ("feats.json", "/feat/112"),
        (
            "adventure/adventure-cm.json",
            "/adventureData/0/data/7/entries/5/entries/10/entries/7",
        ),
        (
            "adventure/adventure-cm.json",
            "/adventureData/0/data/7/entries/5/entries/10/entries/8",
        ),
    ]
    for i in (303, 143, 41, 211):
        q.append(("spells/spells-xphb.json", f"/spell/{i}"))
    for i in (151, 204):
        p = ("bestiary/bestiary-mm.json", f"/monster/{i}")
        e = read(*p)
        require(
            e["name"] in ("Gargoyle", "Green Hag")
            and not any(
                "thunder" in str(e.get(k)) for k in ("immune", "resist", "vulnerable")
            ),
            "damage requires review",
        )
        q.append(p)
    return {p + "#" + loc: digest(read(p, loc)) for p, loc in q}


@cache
def cover(dx, dy, radius):
    # Lower and upper sums over a single 5 ft square on the 2.5 ft plane.
    # All offsets are from a grid vertex, so each slice is monotone.
    require(dx % 5 == dy % 5 == 2.5 and min(dx, dy) > 0, "bad vertex")

    def width(y):
        extension = math.sqrt(max(0, radius**2 - 2.5**2 - y * y))
        return min(5, max(0, extension - dx + 2.5))

    n = 512
    start = dy - 2.5
    lower = sum(width(start + 5 * i / n) for i in range(1, n + 1))
    upper = lower + width(start) - width(start + 5)
    grid.consistent(upper / n < 2.5 or lower / n >= 2.5, "ambiguous half square")
    return lower / n >= 2.5


def clear(a, b):
    x, y = a[0] - 21.5, a[1] - 5.5
    u, v = b[0] - 21.5, b[1] - 5.5
    # An independent segment vs. circle intersection test.
    if min(x * x + y * y, u * u + v * v) <= 1:
        return False
    if x * (x - u) + y * (y - v) <= 0 or u * (u - x) + v * (v - y) <= 0:
        return True
    return (x * v - u * y) ** 2 > (u - x) ** 2 + (v - y) ** 2


def audit(mode, key, row):
    allies, foes, victim = row["allies"], row["foes"], row["victim"]
    r = row["radius"]
    base = allies[0]
    points = {}
    for x2 in range(37, 52, 2):
        for y2 in range(5, 20, 2):
            vertex = (x2 / 2, y2 / 2)
            d2 = (x2 - 43) ** 2 + (y2 - 11) ** 2
            if (
                x2 + y2 < 56
                or d2 > (7.5 + 2 * row["slack"]) ** 2
                or not clear(base, vertex)
            ):
                continue
            a, b = sorted(
                (math.ceil(abs(s - t)) for s, t in zip(base, vertex, strict=True))
            )
            distance = (b + (a // 2 if mode == "alternating" else 0)) * 5
            if distance > (60 if r == 10 else 150):
                continue

            def hit(cell, point=vertex):
                return cover(
                    abs(cell[0] - point[0]) * 5, abs(cell[1] - point[1]) * 5, r
                )

            friends = sum(hit(t) for t in [*allies, victim])
            victims = sum(hit(t) and clear(t, vertex) for t in foes)
            points[vertex] = distance, friends, victims
    observed = {
        (q["x"], q["y"]): (q["distance"], q["protectedCount"], q["targets"])
        for q in row["points"]
    }
    grid.consistent(
        len(observed) == len(row["points"]) and observed == points,
        "different distance, template or obstacle",
    )


def summary():
    raw = json.loads(subprocess.check_output(["node", str(HERE / "lily_kitchen.mjs")]))
    groups = {m: {} for m in grid.MODES}
    out = []
    for row in raw:
        m = row["mode"]
        key = (row["scene"], row["victim"][0], row["radius"], row["slack"])
        require(key not in groups[m] and row["victim"][1] == 7, "repeated site")
        groups[m][key] = row
        options = [p for p in row["points"] if p["targets"] and not p["protectedCount"]]
        out.append(
            {
                "mode": m,
                "scene": key[0],
                "caster": str(row["allies"][0]),
                "others": str(row["allies"][1:]),
                "foes": str(row["foes"]),
                "victim": str(row["victim"]),
                "radius": key[2],
                "inset": -key[3] if key[3] else 0,
                "considered": len(row["points"]),
                "safe": len(options),
                "most": max([p["targets"] for p in options] + [0]),
                "locations": str(
                    [(p["x"], p["y"], p["distance"], p["targets"]) for p in options]
                ),
                "rankEligible": False,
            }
        )
    require(len(out) == 128, "missing geometry")
    return grid.choose(groups, audit), out
