"""Paired witnesses for occupancy, ranges and cover, including the pre-charge board."""

import json
import subprocess
from itertools import product
from pathlib import Path

from . import militia_positions
from .chain_catalog import require
from .grid_policy import choose, consistent
from .ironrot_grid import gap


def check(mode, key, r):
    u = r["units"]
    spaces = [tuple(p) for b in u for p in b]
    require(len(spaces) == len(set(spaces)) == 19 and len(u) == 10, "overlapping position")
    for i, j in product(range(10), repeat=2):
        parts = [(gap(mode, a, b), a, b) for a in u[i] for b in u[j]]
        d = min(t[0] for t in parts)
        blocked = {tuple(x) for k, g in enumerate(u) if k not in (i, j) for x in g}
        cov = i != j and all(militia_positions.cover(a, b, blocked) for n, a, b in parts if n == d)
        consistent(d == r["distances"][i][j] and cov == r["cover"][i][j], "stale cover or reach")
    if not key & 6:
        require(not r["clear"], "unexpected safe location for attack")
    # The centaur has a ten-foot pike. Both veterans start with blades drawn.
    consistent(max(r["distances"][7][j] for j in range(7, 10)) <= 30, "mass cure region")


def build():
    boards, _ = militia_positions.build()
    data = json.loads(
        subprocess.check_output(
            ["node", str(Path(__file__).with_suffix(".mjs"))], input=json.dumps(boards).encode(), timeout=90
        )
    )
    pairs = {}
    for mode, group in data.items():
        require(len(group) == 8, "missing move")
        pairs[mode] = dict(enumerate(group))
        for i, row in enumerate(group):
            start = boards[mode]["packed-distant"]
            friends = [
                boards[mode]["packed-closed" if i & (2 << j) else "packed-distant"]["friends"][j]
                for j in range(2)
            ]
            want = (
                [[t] for t in start["team"]]
                + [[[5, 0, 0] if i & 1 else start["origin"]]]
                + friends
                + start["militia"]
            )
            require(row["units"] == want, "board drift")
    select = choose(pairs, check)
    return boards, data, select
