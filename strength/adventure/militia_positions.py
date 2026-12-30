"""Same board, movement and reach for both parties. Use grid_policy for whole batches."""

import json
import subprocess
from itertools import pairwise, product
from pathlib import Path

from .chain_catalog import require
from .grid_policy import choose, consistent
from .ironrot_grid import gap


def route(mode, cells, occupied, parity=0):
    cost = 0
    for a, b in pairwise(cells):
        x, y, z = [abs(r - s) for r, s in zip(a, b, strict=True)]
        require(max(x, y) == 5 and z == 0, "invalid step")
        if any(
            (i, j, 0) in occupied for i, j in product({a[0], b[0]}, {a[1], b[1]}) if (i, j, 0) != tuple(a)
        ):
            return None
        cost += 5
        if mode == "alternating" and x and y:
            cost += 5 * parity
            parity ^= 1
    return cost, parity


def cover(a, b, blocked):
    # Independent interpolation of the traversal between cell centres.
    u, v = sorted((tuple(a), tuple(b)))
    n = max(abs(i - j) // 5 for i, j in zip(u, v, strict=True))
    for t in range(1, n):
        cell = tuple(
            i + (1 if j >= i else -1) * 5 * ((2 * t * (abs(j - i) // 5) + n) // (2 * n))
            for i, j in zip(u, v, strict=True)
        )
        if cell in blocked:
            return True
    return False


def audit(mode, key, row):
    team = row["team"]
    boxes = row["friends"] + row["militia"]
    require(
        len(team) == 4 and team[1] == [0, 0, 0] and [len(x) for x in boxes] == [4, 4, 1, 1, 4],
        "wrong footprints",
    )
    blocks = [tuple(p) for p in team] + [tuple(p) for b in boxes for p in b]
    require(len(set(blocks)) == len(blocks) and all(n % 5 == 0 for p in blocks for n in p), "bad placement")
    require(row["origin"] == [45, 0, 0] and tuple(row["origin"]) not in blocks, "bad starting cell")
    # A conservative upper bound on telepathic range, even during movement.
    first, second = (turn["path"] for turn in row["follow"])
    require(
        all(sum(abs(x - y) for x, y in zip(a, b, strict=True)) <= 120 for a in first for b in second),
        "telepathy out of range",
    )
    landed = []
    for i, wing in enumerate(row["follow"]):
        consistent(
            row["hold"][i]["reach"] == [min(gap(mode, t, v) for v in boxes[i]) for t in team], "spell range"
        )
        path = wing["path"]
        require(path[0] == row["friends"][i][0] and path[-1] == [5, -10 if i == 0 else 5, 0], "bad flank")
        other = (
            {tuple(p) for p in team + ([] if i else boxes[1]) + [p for cells in boxes[2:] for p in cells]}
            | {tuple(row["origin"]) if key.endswith("-closed") else (5, 0, 0)}
            | set(landed)
        )
        restricted = {(a - x, b - y, 0) for a, b, _ in other for x, y in product((0, 5), repeat=2)}
        checked = route(mode, path, restricted)
        end = [(path[-1][0] + x, path[-1][1] + y, 0) for x, y in product((0, 5), repeat=2)]
        consistent(checked is not None and wing["feet"] == checked[0] <= 40, "flank exceeds movement")
        consistent([min(gap(mode, x, t) for x in end) for t in team] == wing["reach"], "pincer reach")
        consistent(
            wing["cover"]
            == [
                all(cover(e, t, other) for e in end if gap(mode, e, t) == wing["reach"][j])
                for j, t in enumerate(team)
            ],
            "pincer cover",
        )
        landed += end
    pos = row["positions"]
    require(
        pos and len(pos) == len({tuple(v["to"]) for v in pos}) == len(row["moves"]), "empty or copied action"
    )
    consistent(row["links"] == [[gap(mode, a, b) for b in team] for a in team], "ally distance")
    for i, slot in enumerate(pos):
        to = slot["to"]
        cells = slot["path"]
        require(cells[0] == row["origin"] and cells[-1] == to, "changed route")
        consistent(
            route(mode, cells, blocks) == (slot["feet"], slot["carry"]) and slot["feet"] <= 40, "approach"
        )
        reach = [gap(mode, to, p) for p in team]
        consistent([cover(to, t, blocks) for t in team] == slot["cover"], "claw cover")
        others = [min(gap(mode, to, p) for p in b) for b in boxes]
        consistent(
            reach == slot["reach"] and min(reach) <= 10 and others == slot["other"], "claw or dance range"
        )
        # Attainable endpoints are at most five feet apart after this charge.
        require(len(row["moves"][i]) == len(pos), "bad follow-up table")
        for j, other in enumerate(pos):
            end = other["to"]
            amount = 0 if i == j else None
            if i != j and max(abs(a - b) for a, b in zip(to, end, strict=True)) == 5:
                step = route(mode, [to, end], blocks, slot["carry"])
                if step and step[0] + slot["feet"] <= 40:
                    amount = step[0]
            consistent(row["moves"][i][j] == amount, "new charge or reset parity")


def build():
    batches = json.loads(
        subprocess.check_output(["node", str(Path(__file__).with_suffix(".mjs"))], timeout=90)
    )
    require(all(len(v) == 10 for v in batches.values()), "missing engagement")
    for k, row in batches["square"].items():
        require(
            k in batches["alternating"]
            and all(row[x] == batches["alternating"][k][x] for x in ("origin", "team", "friends", "militia")),
            "different initial positions",
        )
    return batches, choose(batches, audit)
