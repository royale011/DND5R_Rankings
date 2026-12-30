"""Independent price and occupancy checks for the low road on map 4.1."""

import json
import subprocess
from pathlib import Path

from .chain_catalog import require
from .fort_map import between, cells, shortest, travel
from .grid_policy import MODES, choose, consistent
from .watch_trail import BASE, CIVIL, FOES, SLOTS, TRACK

LAYOUT = tuple(zip((*SLOTS, *FOES, *CIVIL), (1, 1, 1, 1, 1, 2, 2, 1, 1, 2), strict=True))


def audit(mode, name, row):
    reference, local = row
    require(
        reference["pose"] and len({t for p, n in LAYOUT for t in cells(p, n)}) == 19, "invalid deployment"
    )
    consistent(reference["distances"] == local["distances"], "map 4.1 ranges")
    consistent(min(reference["distances"][i][7] for i in range(4)) == 50, "displaced patrol")
    consistent(reference["paths"] == local["paths"], "corner or movement cost")


def verify():
    inputs = {}
    local = {}
    for mode in MODES:
        inputs[mode] = {}
        local[mode] = {}
        for tag, floor in (("rock", TRACK), ("open", BASE)):
            paths = []
            costs = []
            for start in SLOTS:
                for goal in sorted(floor):
                    routes = shortest(mode, start, 1, goal, 1, 5, limit=170, floor=floor)
                    require(routes is not None, "unverified lane")
                    path, paid, _ = routes
                    require(path[0] == start and all(p in floor for p in path), "missing approach")
                    costs.append(travel(mode, path, floor=floor)[0] if path else -1)
                    require(paid == costs[-1], "path billed twice")
                    paths.append(path)
            inputs[mode][tag] = {"cells": sorted(floor), "units": LAYOUT, "paths": paths}
            local[mode][tag] = {
                "distances": [[between(mode, p, n, q, t) for q, t in LAYOUT] for p, n in LAYOUT],
                "paths": costs,
            }
    results = json.loads(
        subprocess.check_output(
            ["node", str(Path(__file__).with_suffix(".mjs"))], input=json.dumps(inputs).encode(), timeout=45
        )
    )
    paired = {m: {k: (results[m][k], v) for k, v in d.items()} for m, d in local.items()}
    return results, choose(paired, audit)
