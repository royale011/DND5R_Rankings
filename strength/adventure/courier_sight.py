"""Check the dragon's chosen corner and cover against the map, using rational intervals."""

from collections import Counter
from fractions import Fraction
from functools import lru_cache
from itertools import pairwise, product

from . import contest_audit as battle
from . import courier_limit
from . import dens_grid as floor
from . import grid_policy as grid
from .field_profiles import require
from .grasp_audit import dice


def cuts(a, b):
    result = {Fraction(0), Fraction(1)}
    for axis in (0, 1):
        lo, hi = sorted((a[axis], b[axis]))
        if hi == lo:
            continue
        for k in range(int(lo // 5), int(hi // 5) + 1):
            edge = 5 * k + Fraction(5, 2)
            if lo < edge < hi:
                result.add((edge - a[axis]) / (b[axis] - a[axis]))
    if b[2] != a[2]:
        for h in (10, 35):
            t = Fraction(h - a[2], b[2] - a[2])
            if 0 < t < 1:
                result.add(t)
    times = sorted(result)
    return sorted(result - {Fraction(0), Fraction(1)}) + [
        (s + t) / 2 for s, t in pairwise(times)
    ]


def rays(a, b):
    def entered(x):
        u = (x + Fraction(5, 2)) / 5
        return [int(u) * 5] if u.denominator > 1 else [int(u - 1) * 5, int(u) * 5]

    for t in cuts(a, b):
        x, y, z = [p + t * (q - p) for p, q in zip(a, b, strict=True)]
        if any(floor.wall((i, j, z)) for i, j in product(entered(x), entered(y))):
            return False
    return True


@lru_cache(maxsize=4096)
def view(origin, target):
    answers = []
    for dx, dy in product((-1, 1), repeat=2):
        corner = [
            origin[0] + Fraction(15 * dx, 2),
            origin[1] + Fraction(15 * dy, 2),
            origin[2],
        ]
        points = [
            [target[0] + Fraction(5 * x, 2), target[1] + Fraction(5 * y, 2), target[2]]
            for x, y in product((-1, 1), repeat=2)
        ]
        lines = sum(rays(corner, pt) for pt in points)
        centre = rays(corner, target)
        through = bool(centre or lines)
        bonus = 0 if lines == 4 else 2 if lines >= 2 else 5 if through else None
        answers.append(
            {
                "from": corner,
                "start": [origin[0] + 5 * dx, origin[1] + 5 * dy, origin[2]],
                "through": through,
                "center": centre,
                "lines": lines,
                "bonus": bonus,
            }
        )
    return max(answers, key=lambda x: (x["center"], x["lines"]))


def check(m, r):
    entry = r["carrierTest"]["room"]
    if not entry["room"]:
        return
    c = entry["room"]
    acting = entry["id"]
    flight = acting == "wizard"
    f = r["route"]
    require(
        c["initial"][0][0] == acting
        and c["initial"][0][1:3] == [entry["arrived"]["hp"], entry["arrived"]["temp"]],
        "changed entry",
    )
    order = {e["role"]: e for e in c["order"]}
    for role, mod in (("Sablewing", 12), ("Darkmantles", 3)):
        face = battle.face(r["seed"], role)
        require(
            order[role]["face"] == face and order[role]["total"] == face + mod,
            "new hostile initiative",
        )
    require(
        order["courier"]["total"] == f["join"]["hero"] and len(order) == 3,
        "initiative reset",
    )
    pending = [e for e in entry["events"] if e["op"] == "opposition"]
    positions = {q[0]: q[-1] for q in c["initial"]}
    calls = Counter()

    def die(key, faces):
        calls[key] += 1
        return dice(r["seed"], key, calls[key], faces)

    screen = None
    damage = None
    shot = None
    for n, who, op, *v in c["tape"]:
        key = f"{n}/{who}/"
        if op == "flight":
            unit, meta = v
            positions[unit] = battle.check_flight(meta, positions[unit], m)
        if op == "breath":
            ray, targets, ds = v
            require(
                who == "Sablewing"
                and targets == [acting]
                and ds == [die(key + "breath", 8) for _ in range(12)],
                "wrong breath",
            )
            require(n <= len(pending), "attack beyond exit")
            point = pending[n - 1]["point"]
            grid.consistent(
                point in ray["cells"] and floor.span(m, ray["start"], point) <= 60,
                "breath missed target",
            )
            if pending[n - 1]["index"] > 2:
                x = view(tuple(positions[who]), tuple(point))
                grid.consistent(
                    x["center"]
                    and x["from"] == ray["origin"]
                    and x["start"] == ray["start"]
                    and ray["center"] == point,
                    "different origin",
                )
            damage = sum(ds)
        if op == "cover":
            label, x = v
            p = pending[n - 1]
            require(
                label in ("breath", "insects") and p["index"] > 2,
                "unearned tunnel cover",
            )
            grid.consistent(
                view(tuple(positions["Sablewing"]), tuple(p["point"])) == x
                and x["through"],
                "cover through rock",
            )
            screen = x["bonus"]
        if op == "save" and v[0] == acting and v[1] in ("breath", "insects"):
            _, source, stat, ds, mod, penalty, dc, passed, legend, bias = v
            require(
                ds == [die(key + acting + "/" + source + "/save", 20) for _ in ds]
                and stat == 1
                and not legend
                and dc == (18 if source == "breath" else 17)
                and passed
                == ((max(ds) if bias > 0 else min(ds)) + mod - penalty >= dc),
                "wrong Dexterity save",
            )
            base = (
                1
                if flight
                else next(x["stats"][1] for x in r["released"] if x["id"] == acting)
            )
            if pending[n - 1]["index"] > 2:
                require(screen is not None, "unpriced cover")
            require(mod == base + (screen or 0), "incorrect cover modifier")
            screen = None
            if source == "breath":
                shot = damage // (2 if passed else 1)
        if op == "hit" and v[0] == acting:
            _, source, value, hp, after, buffer, left = v
            require(
                after == max(0, hp - max(0, value - buffer))
                and left == max(0, buffer - value),
                "lost temporary hp",
            )
            if source == "breath":
                require(value == shot, "different damage")
                shot = None
    require(shot is None and screen is None, "unpaid effect")
    grid.consistent(courier_limit.conflict(r) is None, "pursuer intersects wall")
