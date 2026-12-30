"""A line through both grilles is necessary but never proves identification or a hit."""

from fractions import Fraction as F
from functools import lru_cache
from itertools import product

from strength.adventure import grid_policy as grid
from strength.adventure import pantry_report
from strength.adventure.chain_catalog import read, require
from strength.adventure.validation import digest

# Fig. 6.2, 10 ft per printed square. Local coordinates in feet,
# origin at SW corner of 29. No assumed manticore stands in the throat.
APERTURE = (20, 40)
BARS = (-10, 0)
EAST = tuple((75, y) for y in range(5, 46, 5))
COFFER = (5, 25)
DETOUR = tuple((x, 25) for x in range(75, 4, -5))
POSTS = {
    "front": ((20, -20), (30, -20), (10, -30), (40, -30)),
    "back": ((20, -35), (30, -35), (10, -45), (40, -45)),
}


def facts():
    text = [
        read(pantry_report.ATG, f"/adventureData/0/data/1/entries/9/entries/{n}")
        for n in (22, 23, 25)
    ]
    require(
        "touches one of the coffers" in str(text[0])
        and "fire their tail spikes through" in str(text[1])
        and "spy-holes" in str(text[2]),
        "changed obstacle",
    )
    entries = []
    for source, i in (("mm", 264), ("xmm", 290)):
        m = read("bestiary/bestiary-" + source + ".json", "/monster/" + str(i))
        require(
            m["name"] == "Manticore"
            and m["size"] == ["L"]
            and m["passive"] == 11
            and "darkvision 60 ft." in str(m["senses"]).lower()
            and "100/200 ft." in str(m["action"][-1]),
            "changed monster",
        )
        entries.append(digest(m))
    return [digest(text), entries]


def trap(what):
    require(
        what in ("walk", "inspect", "touch-chest", "touch-stones"), "unknown object"
    )
    contact = what in ("touch-chest", "touch-stones")
    return {"dropped": contact, "released": contact, "pickup": False}


def squares(post):
    x, y = post
    return tuple((x + u, y + v) for u, v in product((0, 5), repeat=2))


def ray(start, end):
    a, b = start
    x, y = end
    require(b < -10 and y > 0, "not opposite rooms")
    return tuple(F(a * (y - k) + x * (k - b), y - b) for k in BARS)


def sight(start, end):
    left, right = APERTURE
    return all(left < x < right for x in ray(start, end))


def distance(mode, origin, target):
    a, b = sorted(abs(x - y) for x, y in zip(origin, target, strict=True))
    grid.consistent(mode in grid.MODES and not a % 5 and not b % 5, "invalid grid")
    return b + (a // 10 * 5 if mode == "alternating" else 0)


def audit(mode, tag, values):
    occupied = set()
    for pair in values:
        cells = squares(pair)
        grid.consistent(
            len(cells) == 4
            and not occupied.intersection(cells)
            and all(0 < x < 50 and -50 < y < -10 for x, y in cells),
            "bad guard placement",
        )
        occupied.update(cells)
        for u, t in product(cells, (*EAST, *DETOUR)):
            dx, dy = [abs(i - j) // 5 for i, j in zip(u, t, strict=True)]
            first = min(dx, dy)
            charged = 5 * abs(dx - dy) + sum(
                5 * (1 + int(mode == "alternating" and j % 2 == 1))
                for j in range(first)
            )
            grid.consistent(distance(mode, u, t) == charged, "range mismatch")
            # Independent wall-plane calculation for the open interval.
            lower, upper = APERTURE
            r = t[1] - u[1]
            grid.consistent(
                sight(u, t)
                == all(
                    lower * r < u[0] * r + (t[0] - u[0]) * (k - u[1]) < upper * r
                    for k in BARS
                ),
                "inconsistent sight",
            )


def decision():
    return grid.choose({g: POSTS for g in grid.MODES}, audit)


@lru_cache(None)
def observers(mode, case, p, lit):
    result = []
    for i, q in enumerate(POSTS[case]):
        legal = [distance(mode, t, p) for t in squares(q) if sight(t, p)]
        if legal and min(legal) <= (200 if lit else 60):
            result.append((i, min(legal)))
    return tuple(result)


# Identify the occupied turn boundaries in the old continuous move log.
# The adjacent east corridor has an opening only between y=40 and y=50.
# Do not project a wall-free line beyond the corner simply because the
# next turn begins in the corridor.
def exits(origin):
    x, y = origin
    return F(y * (93 - 80) + 45 * (80 - x), 93 - x)


def pauses(mode, placement, lit, travel):
    reachable = {p: observers(mode, placement, p, lit) for p in EAST}
    for cell in (s for q in POSTS[placement] for s in squares(q)):
        grid.consistent(exits(cell) < 40, "unexamined line through eastern opening")
    rows = {}
    for stamp, actor, before, after, *_ in travel:
        rows[actor, stamp] = tuple(after)
    return {
        who: tuple(
            (t, p[1] - 210, len(found))
            for (person, t), p in rows.items()
            if person == who
            and p[2] == -30
            and p[0] == -135
            and (found := reachable.get((75, p[1] - 210)))
        )
        for who in ("rogue", "warlock")
    }


def exposure(segments):
    rows = []
    for (arm, seed, route), travel in sorted(segments.items()):
        for mode, arrangement, lit in product(grid.MODES, POSTS, (False, True)):
            for actor, T in pauses(mode, arrangement, lit, travel).items():
                rows.append(
                    {
                        "plan": arm,
                        "seed": seed,
                        "route": route,
                        "grid": mode,
                        "post": arrangement,
                        "lit": int(lit),
                        "actor": actor,
                        "stops": len(T),
                        "possible": sum(n for t, y, n in T),
                        "times": " ".join(str(t) for t, _, _ in T),
                        "rankEligible": False,
                    }
                )
    return rows


def chart():
    decision()
    return [
        {
            "grid": mode,
            "post": name,
            "route": label,
            "lit": int(lit),
            "step": j,
            "x": p[0],
            "y": p[1],
            "lines": len(seen),
            "closest": min((d for _, d in seen), default=""),
            "rankEligible": False,
        }
        for mode, name, (label, path), lit in product(
            grid.MODES, POSTS, (("east", EAST), ("chests", DETOUR)), (False, True)
        )
        for j, p in enumerate(path)
        for seen in (observers(mode, name, p, lit),)
    ]
