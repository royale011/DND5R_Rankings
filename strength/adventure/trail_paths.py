"""First safe approach to a downed soldier, tested against both distance conventions."""

import heapq
import json
import subprocess
from functools import lru_cache
from itertools import product
from pathlib import Path

from .chain_catalog import require
from .grid_policy import choose, consistent
from .ironrot_grid import gap
from .trail_grid import build


def routes(mode, board, withdraw):
    u = board["units"]
    start = tuple(u[0][0])
    foes = {tuple(p) for cells in u[4:7] for p in cells}
    reserved = {tuple(p) for cells in u[1:] for p in cells}

    @lru_cache(None)
    def threatened(pt):
        return sum(1 << i for i in range(4, 7) if min(gap(mode, pt, t) for t in u[i]) <= 10)

    q = [(0, 0, 0, start, (start,))]
    seen = set()
    found = {}
    while q:
        spent, bend, carry, cell, path = heapq.heappop(q)
        if (cell, carry) in seen:
            continue
        seen.add((cell, carry))
        if cell not in reserved:
            dist = [min(gap(mode, cell, t) for t in unit) for unit in u]
            for j in range(3):
                if j not in found and dist[7 + j] <= 5:
                    found[j] = {"feet": spent, "path": path, "reach": dist}
            if len(found) == 3:
                break
        if spent >= 100:
            continue
        x, y, _ = cell
        for dx, dy in product((-5, 0, 5), repeat=2):
            if not (dx or dy):
                continue
            dest = x + dx, y + dy, 0
            if not (-10 <= dest[0] <= 75 and -30 <= dest[1] <= 30):
                continue
            if dest in foes or (x + dx, y, 0) in foes or (x, y + dy, 0) in foes:
                continue
            if not withdraw and threatened(cell) & ~threatened(dest):
                continue
            extra = mode == "alternating" and dx and dy
            cost = spent + 5 + (5 if extra and carry else 0)
            parity = 1 - carry if extra else carry
            if cost <= 100 and (dest, parity) not in seen:
                heapq.heappush(q, (cost, bend + abs(dest[1]), parity, dest, (*path, dest)))
    return [found.get(j) for j in range(3)]


def prepare():
    boards, frames, orig = build()
    plans = {
        m: [[routes(m, b, avoid) for avoid in (False, True)] for b in blocks] for m, blocks in frames.items()
    }
    measured = json.loads(
        subprocess.check_output(
            ["node", str(Path(__file__).with_suffix(".mjs"))],
            input=json.dumps([frames, plans]).encode(),
            timeout=90,
        )
    )
    cases = {m: {str(i): v for i, v in enumerate(values)} for m, values in plans.items()}

    def verify(mode, key, row):
        for h, trip in enumerate(row):
            for j, target in enumerate(trip):
                receipt = measured[mode][int(key)][h][j]
                if not target:
                    require(receipt is None, "unproven route")
                    continue
                consistent(
                    receipt["feet"] == target["feet"] <= 100
                    and receipt["reach"] == target["reach"]
                    and receipt["touch"]
                    and (h or not receipt["leaves"]),
                    "failed rescue route",
                )

    pick = choose(cases, verify)
    if orig["quarantined"]:
        pick = orig
    return boards, frames, plans, pick
