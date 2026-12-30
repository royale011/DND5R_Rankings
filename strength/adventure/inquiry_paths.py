"""Physical controls. Recheck both distances before making one batch-wide selection."""

import json
import subprocess
from pathlib import Path

from . import grid_policy
from .chain_catalog import require

# Known axial/diagonal order. No step inferred from a line through a wall.
PATHS = {
    "beside": ("", ()),
    "near": ("ds", ()),
    "reach": ("ddssss", ()),
    "rubble": ("dssss", (2, 4)),
    "gate": ("ddddssss", ()),
}


def audit(mode, key, row):
    steps, rough = PATHS[key]
    require(row["cells"][0] == [0, 0, 0] and row["rough"] == list(rough), "route changed")
    require(len(steps) == len(row["cells"]) - 1, "missing steps")
    x = y = 0
    ledger = []
    alt = mode == "alternating"
    for j, letter in enumerate(steps, start=1):
        x += 5
        if letter == "d":
            y += 5
        require(row["cells"][j] == [x, y, 0], "different route")
        fee = 10 if alt and letter == "d" and y % 10 == 0 else 5
        ledger.append(fee * (2 if j in rough else 1))
    require(row["target"] == [x + 5, y, 0], "wrong endpoint")
    expected = (ledger, sum(ledger), int(alt and y % 10 != 0), x + 5 + (5 * (y // 10) if alt else 0), 5)
    grid_policy.consistent(
        tuple(row[k] for k in ("ledger", "travel", "carry", "sight", "touch")) == expected,
        "local reach, parity or interaction",
    )


def routes():
    raw = subprocess.check_output(["node", str(Path(__file__).with_suffix(".mjs"))], timeout=15)
    pairs = json.loads(raw)
    require(all(set(t) == PATHS.keys() for t in pairs.values()), "missing movement control")
    return pairs, grid_policy.choose(pairs, audit)
