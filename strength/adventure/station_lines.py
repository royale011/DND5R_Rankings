"""Check every mixed defensive position, not just the two end formations."""

import json
import subprocess
from itertools import product
from pathlib import Path

from .chain_catalog import require
from .grid_policy import choose, consistent
from .ironrot_grid import gap

START = ((30, 0), (35, -5), (35, 5), (50, -10), (50, 10))
COVER = ((30, 15), (35, -15), (35, 15), (55, -5), (55, 5))


def audit(mode, key, group):
    ahead, width = map(int, key.split("-"))
    origins = [[(25 if ahead == 2 else 10 * ahead) + x, y, 0] for y, x in product((0, 5), repeat=2)]
    require(origins == group["origin"] and len(group["rows"]) == 32, "wrong stances")

    if ahead == 2:
        require(not set(COVER) & {(x, y) for x, y, z in origins}, "occupied arrival")
        consistent(group["cost"] == 25 + 5 * int(width == 5) and group["cost"] <= 50, "unpaid passage")

    def seen(p):
        x, y, _ = p
        return ahead == 2 or any(
            2 * abs(v * (x - 20) + y * (20 - u)) <= width * (x - u) for u, v, _ in origins
        )

    def distance(p):
        return min(gap(mode, q, p) for q in origins)

    points = [[x, y, 0] for x in range(25, 66, 5) for y in range(-25, 26, 5)]
    expected = [p for p in points if seen(p) and 10 < distance(p) <= 60]
    consistent(group["centers"] == expected, "unchecked spell centers")
    for bits, row in enumerate(group["rows"]):
        people = [(*(COVER[i] if bits >> i & 1 else START[i]), 0) for i in range(5)]
        require(len(set(people)) == 5, "occupied")
        steps = [gap(mode, p, (*a, 0)) for p, a in zip(people, START, strict=True)]
        consistent(steps == row["moves"] and max(steps) <= 15, "retreat after standing")
        consistent([seen(p) for p in people] == row["seen"], "newly hidden allies")
        consistent(
            [distance(p) for p in people] == row["range"] and (ahead == 2 or min(row["range"]) > 10),
            "hammer reach",
        )
        masks = [sum(1 << j for j, p in enumerate(people) if gap(mode, p, q) <= 10) for q in expected]
        consistent(row["area"] == masks, "off-center burst")


def build():
    data = json.loads(subprocess.check_output(["node", str(Path(__file__).with_suffix(".mjs"))], timeout=90))
    return data, choose(data, audit)


class View:
    def __init__(self, group, index):
        r = group["rows"][index]
        self.visible = sum(1 << j for j, x in enumerate(r["seen"]) if x)
        self.ranges = r["range"]
        self.points = tuple(zip(group["centers"], r["area"], strict=True))
        self.cached = {}

    def burst(self, standing):
        known = standing & self.visible
        if not known:
            return None
        if known not in self.cached:
            self.cached[known] = max(
                self.points,
                key=lambda t: ((t[1] & known).bit_count(), bool(t[1] & known & 1), -abs(t[0][1]), -t[0][0]),
            )
        return self.cached[known]
