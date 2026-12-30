"""Verify the same engagement, burst and sight ranges in both grid conventions."""

import json
import subprocess
from itertools import product
from pathlib import Path

from .chain_catalog import require
from .grid_policy import choose, consistent
from .ironrot_grid import gap
from .militia_positions import cover, route


def tiles(c):
    x, y, z = c
    return [[x + a, y + b, z] for b, a in product((0, 5), repeat=2)]


def audit(m, tag, r):
    def dist(a, b):
        return min(gap(m, x, y) for x in a for y in b)

    require(len(r["views"]) == 16 and all(len(v) == 4 for v in (r["team"], r["enemy"])), "incomplete board")
    consistent(
        [dist([t], r["enemy"]) for t in r["team"]] == r["fromParty"] and r["fromParty"][1] == int(tag),
        "spell range",
    )
    consistent(dist(r["enemy"], [r["door"]]) == r["toDoor"] == 15, "siege stand-off")
    for mask, frame in enumerate(r["views"]):
        units = frame["units"]
        players = [[0, -5, 0], *r["team"][1:]] if mask & 8 else r["team"]
        expect = [[t] for t in players] + [
            tiles(
                (r["front"][j] if not j or int(tag) != 95 else r["advance"][j][8])
                if mask >> j & 1
                else r["initial"][j]
            )
            for j in range(3)
        ]
        consistent(frame["range"] == [dist([t], r["enemy"]) for t in players], "range after move")
        if mask & 8:
            start = r["views"][mask - 8]
            consistent(
                gap(m, players[0], r["team"][0]) == 5
                and frame["leaves"]
                == [
                    enemy
                    for enemy, reach in ((4, 5), (5, 10), (6, 10))
                    if start["reach"][0][enemy] <= reach < frame["reach"][0][enemy]
                ],
                "inconsistent exposure",
            )
        require(units == expect, "incorrect turn position")
        all_cells = [tuple(c) for unit in units for c in unit] + [tuple(t) for t in r["guards"] + r["enemy"]]
        require(len(all_cells) == len(set(all_cells)), "overlapping combatants")
        for i, j in product(range(7), repeat=2):
            d = dist(units[i], units[j])
            consistent(frame["reach"][i][j] == d, "attack distance")
            block = {tuple(c) for k, u in enumerate(units) if k not in (i, j) for c in u}
            blocked = i != j and all(
                cover(a, b, block) for a in units[i] for b in units[j] if gap(m, a, b) == d
            )
            consistent(blocked == frame["cover"][i][j], "cover")
    for j, path in enumerate(r["advance"]):
        require(path[0] == r["initial"][j] and path[-1] == r["front"][j], "different positions")
        blocks = {tuple(t) for t in r["team"] + r["guards"] + r["enemy"]}
        for k in range(3):
            if k != j:
                blocks.update(tuple(t) for place in ("initial", "front") for t in tiles(r[place][k]))
        limits = {(x - dx, y - dy, z) for x, y, z in blocks for dx, dy in product((0, 5), repeat=2)}
        receipt = route(m, path, limits)
        consistent(
            receipt is not None and r["walk"][j] == dict(zip(("feet", "carry"), receipt, strict=True)),
            "unpaid path",
        )
        exit_ = r["exits"][j]
        require(exit_[0] == r["guards"][j], "wrong evacuee")
        cost = route(
            m, exit_, {tuple(p) for v in r["initial"] for p in tiles(v)} | {tuple(p) for p in r["enemy"]}
        )
        consistent(
            cost is not None
            and cost[0] <= 30
            and all(
                dist([exit_[-1]], unit) > (5 if k == 4 else 10)
                for view in r["views"]
                for k, unit in enumerate(view["units"][4:], 4)
            )
            and len({tuple(path[-1]) for path in r["exits"]}) == 3,
            "unpaid or unfinished Disengage",
        )
    for h in r["hall"].values():
        pts = h["targets"]
        require(len(pts) == len(set(map(tuple, pts))) == 5 and len(h["points"]) == 99, "incomplete guards")
        consistent(h["range"] == [dist([t], r["enemy"]) for t in pts], "room attacks")
        consistent(h["ally"] == [[gap(m, t, v) for t in pts] for v in pts], "aid range")
        expect = {(int(tag) + dx, y, 0) for dx, y in product(range(25, 66, 5), range(-25, 26, 5))}
        require(set(map(tuple, h["points"])) == expect, "missing empty center")
        for i, width in enumerate((5, 10)):
            for places, result in ((pts, "visible"), (h["points"], "clear")):
                expected = []
                for x, y, _ in places:
                    expected.append(
                        any(
                            2 * abs(v * (x - r["door"][0]) + y * (r["door"][0] - u)) <= width * (x - u)
                            for u, v, _ in r["enemy"]
                        )
                    )
                consistent(h["sight"][i][result] == expected, "blocked through wall")
        for center, z in zip(h["points"], h["bursts"], strict=True):
            consistent(
                z == {"range": dist([center], r["enemy"]), "distance": [gap(m, center, t) for t in pts]},
                "burst",
            )


def build():
    data = json.loads(subprocess.check_output(["node", str(Path(__file__).with_suffix(".mjs"))], timeout=75))
    for k, r in data["square"].items():
        q = data["alternating"][k]
        require(
            all(
                r[i] == q[i]
                for i in ("team", "guards", "initial", "front", "advance", "exits", "enemy", "door")
            )
            and all(r["hall"][x]["points"] == q["hall"][x]["points"] for x in r["hall"]),
            "changed map",
        )
    return data, choose(data, audit)
