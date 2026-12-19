"""Independently audit the declared local encounter geometry for both whole runs."""

import json
import subprocess
from pathlib import Path

from .chain_catalog import require
from .grid_policy import choose, consistent


def gap(mode, a, b):
    x, y, _ = sorted((abs(x - y) // 5 for x, y in zip(a, b, strict=True)), reverse=True)
    return 5 * (x + (y // 2 if mode == "alternating" else 0))


def audit(mode, key, row):
    formation, reach = key.split("-")
    team = row["team"]
    require(formation in ("packed", "flank", "back") and team[1] == [0, 0, 0], "different opening")
    ref = row["dancer"]
    require(ref == [int(reach), 0, 0] and int(reach) in (5, 10), "changed move")
    boxes = row["fiends"] + row["militia"]
    require([len(g) for g in boxes] == [4, 4, 1, 1, 4], "lost footprints")
    blocks = [tuple(v) for v in team] + [tuple(v) for cells in boxes for v in cells]
    require(
        len(blocks) == len(set(blocks)) and all(x % 5 == 0 for p in blocks for x in p), "bad starting squares"
    )
    require(
        row["cells"] == [[x, 0, 0] for x in range(45, int(reach) - 1, -5)]
        and all(tuple(p) not in blocks for p in row["cells"]),
        "occupied approach",
    )
    consistent(row["feet"] == 45 - int(reach) <= 40 and row["reach"] == int(reach), "incorrect movement")
    consistent(
        row["distances"] == [gap(mode, ref, t) for t in team]
        and row["links"] == [[gap(mode, p, q) for q in team] for p in team]
        and row["other"] == [min(gap(mode, p, ref) for p in g) for g in boxes],
        "aura or target range",
    )


def trial():
    pairs = json.loads(subprocess.check_output(["node", str(Path(__file__).with_suffix(".mjs"))], timeout=15))
    keys = {f"{k}-{r}" for k in ("packed", "flank", "back") for r in (5, 10)}
    for g in pairs.values():
        require(g.keys() == keys, "missing approach")
    for k in keys:
        for field in ("team", "dancer", "fiends", "militia", "cells"):
            require(pairs["square"][k][field] == pairs["alternating"][k][field], "different footprint")
    return pairs, choose(pairs, audit)
